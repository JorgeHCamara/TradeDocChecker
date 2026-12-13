"""HTTP API used by the React frontend.

Run it (with the API key in .env):
    uvicorn checker.api:app --reload

Endpoints:
    GET  /api/health                      for load balancers and uptime checks
    GET  /api/config                      what the frontend needs to know (access code? upload limit?)
    GET  /api/markets                     the markets the checker supports (Brazil, Canada)
    GET  /api/cases?market=ca             list the test cases of a market (for the demo picker)
    GET  /api/cases/{case_id}/{doc}.pdf   one of a test case's PDFs (doc = contract | invoice)
    POST /api/cases/{case_id}/check       check a test case; the response includes its expected results
    POST /api/check                       upload a contract PDF and an invoice PDF and check them
                                          (form field `market`: br or ca, default br)

After `npm run build` in frontend/, the built app is also served at /.

Settings (environment variables, all optional):
    ANTHROPIC_API_KEY             the Claude API key
    ANTHROPIC_API_KEY_PARAMETER   if the key isn't set: the name of an AWS Systems Manager
                                  Parameter Store SecureString holding it (used on AWS)
    DEMO_ACCESS_CODE              if set, running a check needs this code (X-Access-Code header),
                                  so a public demo can't spend the API credits of whoever runs it
    MAX_PDF_MB                    largest accepted upload per PDF (default 10)
"""

import hmac
import json
import os
import re
import tempfile
from functools import lru_cache
from pathlib import Path

import anthropic
from dotenv import load_dotenv
from fastapi import Depends, FastAPI, Form, Header, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool

from checker.extract import ExtractionError
from checker.markets import DEFAULT_MARKET, MARKETS, get_market
from checker.pipeline import check_trade, report_to_dict

load_dotenv()

ROOT = Path(__file__).resolve().parent.parent
CASES_DIR = ROOT / "data" / "cases"
FRONTEND_DIST = ROOT / "frontend" / "dist"


def log_event(event: dict) -> None:
    """One JSON line per check on stdout (CloudWatch Logs on AWS): what ran, the
    result, cost and time. Never document contents: real contracts are confidential."""
    print(json.dumps(event), flush=True)


def read_parameter(name: str) -> str:
    """Read a SecureString from AWS Systems Manager Parameter Store."""
    import boto3  # only needed on AWS (the `aws` extra)

    response = boto3.client("ssm").get_parameter(Name=name, WithDecryption=True)
    return response["Parameter"]["Value"]


def configure_api_key() -> None:
    """On AWS the key lives in Parameter Store, not in the image or the environment."""
    parameter = os.environ.get("ANTHROPIC_API_KEY_PARAMETER")
    if parameter and not os.environ.get("ANTHROPIC_API_KEY"):
        os.environ["ANTHROPIC_API_KEY"] = read_parameter(parameter)


def max_pdf_mb() -> float:
    return float(os.environ.get("MAX_PDF_MB", "10"))


app = FastAPI(title="Trade Document Checker")


@lru_cache
def get_client() -> anthropic.Anthropic:
    """One shared API client. Tests replace it with a fake (app.dependency_overrides)."""
    configure_api_key()
    return anthropic.Anthropic(max_retries=4)


def require_access_code(x_access_code: str | None = Header(default=None)) -> None:
    expected = os.environ.get("DEMO_ACCESS_CODE")
    if not expected:
        return  # no code configured (local use): checks are open
    if not x_access_code or not hmac.compare_digest(x_access_code.encode(), expected.encode()):
        raise HTTPException(401, "Running a check needs a valid access code.")


def run_check(
    contract_pdf: Path, invoice_pdf: Path, client: anthropic.Anthropic, source: str, market: str = DEFAULT_MARKET
) -> dict:
    try:
        result = report_to_dict(check_trade(contract_pdf, invoice_pdf, client=client, market=market))
    except anthropic.AuthenticationError:
        log_event({"event": "check_failed", "source": source, "reason": "authentication"})
        raise HTTPException(500, "The server's Anthropic API key is missing or invalid.")
    except ExtractionError as e:
        log_event({"event": "check_failed", "source": source, "reason": "extraction"})
        raise HTTPException(422, f"Could not read the documents: {e}")
    except anthropic.APIError as e:
        log_event({"event": "check_failed", "source": source, "reason": type(e).__name__})
        raise HTTPException(502, f"The Claude API returned an error: {e}")
    log_event(
        {
            "event": "check",
            "source": source,
            "market": market,
            "verdict": result["verdict"],
            "counts": result["counts"],
            "model": result["model"],
            "cost_usd": result["cost_usd"],
            "seconds": result["seconds"],
            "text_method": result["text_method"],
        }
    )
    return result


def case_dir(case_id: str) -> Path:
    # Only names like case_007 are accepted, so a request can't reach other folders.
    path = CASES_DIR / case_id
    if not re.fullmatch(r"case_\d{3}", case_id) or not path.is_dir():
        raise HTTPException(404, f"No test case named {case_id}")
    return path


def load_expected(path: Path) -> dict:
    return json.loads((path / "expected.json").read_text(encoding="utf-8"))


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/config")
def config() -> dict:
    return {
        "access_code_required": bool(os.environ.get("DEMO_ACCESS_CODE")),
        "max_pdf_mb": max_pdf_mb(),
    }


@app.get("/api/markets")
def list_markets() -> list[dict]:
    return [
        {"id": m.id, "name": m.name, "description": m.description, "commodities": list(m.commodities)}
        for m in MARKETS.values()
    ]


@app.get("/api/cases")
def list_cases(market: str | None = None) -> list[dict]:
    """All test cases, or only those of one market (?market=ca)."""
    cases = []
    for path in sorted(p for p in CASES_DIR.iterdir() if p.is_dir()):
        expected = load_expected(path)
        case_market = expected.get("market", DEFAULT_MARKET)
        if market and case_market != market:
            continue
        cases.append(
            {
                "id": path.name,
                "market": case_market,
                "description": expected["description"],
                "commodity": expected["contract"]["commodity"],
                "expected_issues": sum(1 for s in expected["checks"].values() if s != "PASS"),
            }
        )
    return cases


@app.get("/api/cases/{case_id}/{doc}.pdf")
def case_pdf(case_id: str, doc: str) -> FileResponse:
    if doc not in ("contract", "invoice"):
        raise HTTPException(404, "doc must be contract or invoice")
    return FileResponse(case_dir(case_id) / f"{doc}.pdf", media_type="application/pdf")


@app.post("/api/cases/{case_id}/check", dependencies=[Depends(require_access_code)])
def check_case(case_id: str, client: anthropic.Anthropic = Depends(get_client)) -> dict:
    path = case_dir(case_id)
    expected = load_expected(path)
    result = run_check(
        path / "contract.pdf", path / "invoice.pdf", client, source=case_id,
        market=expected.get("market", DEFAULT_MARKET),
    )
    result["expected"] = {"description": expected["description"], "checks": expected["checks"]}
    return result


@app.post("/api/check", dependencies=[Depends(require_access_code)])
async def check_upload(
    contract: UploadFile,
    invoice: UploadFile,
    market: str = Form(DEFAULT_MARKET),
    client: anthropic.Anthropic = Depends(get_client),
) -> dict:
    try:
        get_market(market)
    except ValueError as e:
        raise HTTPException(400, str(e))
    limit_mb = max_pdf_mb()
    with tempfile.TemporaryDirectory() as tmp:
        paths = {}
        for name, upload in (("contract", contract), ("invoice", invoice)):
            data = await upload.read()
            if len(data) > limit_mb * 1024 * 1024:
                raise HTTPException(413, f"The {name} file is larger than {limit_mb:g} MB.")
            if not data.startswith(b"%PDF"):
                raise HTTPException(400, f"The {name} file is not a PDF.")
            paths[name] = Path(tmp) / f"{name}.pdf"
            paths[name].write_bytes(data)
        # check_trade blocks for ~10 s. This handler is async (to read the
        # uploads), so run the blocking call in a worker thread.
        return await run_in_threadpool(run_check, paths["contract"], paths["invoice"], client, "upload", market)


# Serve the built frontend, if there is one. Mounted last so /api routes win.
if FRONTEND_DIST.is_dir():
    app.mount("/", StaticFiles(directory=FRONTEND_DIST, html=True), name="frontend")
