"""Tests for the HTTP API, using a fake Claude client (no key, no cost)."""

import json
from pathlib import Path

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from checker.api import app, case_dir, get_client
from tests.fakes import recorded, replay_client

CASE_002 = Path(__file__).parent.parent / "data" / "cases" / "case_002"


@pytest.fixture
def api():
    fake = replay_client(recorded("recorded_contract.json"), recorded("recorded_invoice_case_002.json"))
    app.dependency_overrides[get_client] = lambda: fake
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_list_cases(api):
    cases = api.get("/api/cases").json()
    assert len(cases) == len([p for p in CASE_002.parent.iterdir() if p.is_dir()])
    assert cases[1] == {
        "id": "case_002",
        "market": "br",
        "description": cases[1]["description"],
        "commodity": "soybeans",
        "expected_issues": 1,
    }


def test_check_case_returns_report_and_expected_results(api):
    body = api.post("/api/cases/case_002/check").json()

    assert body["verdict"] == "ISSUES FOUND"
    assert body["counts"] == {"FAIL": 1, "REVIEW": 0, "PASS": 8}
    failed = [c for c in body["checks"] if c["status"] == "FAIL"]
    assert [c["name"] for c in failed] == ["quantity_within_tolerance"]
    assert body["invoice"]["quantity"] == {"value": 63800.0, "source": "63,800.000", "verified": True}
    assert body["contract"]["shipment_start"]["value"] == "2026-04-01"
    assert body["expected"]["checks"]["quantity_within_tolerance"] == "FAIL"


def test_upload_check(api):
    files = {
        "contract": ("contract.pdf", (CASE_002 / "contract.pdf").read_bytes(), "application/pdf"),
        "invoice": ("invoice.pdf", (CASE_002 / "invoice.pdf").read_bytes(), "application/pdf"),
    }
    body = api.post("/api/check", files=files).json()

    assert body["verdict"] == "ISSUES FOUND"
    assert "expected" not in body


def test_upload_rejects_non_pdf(api):
    files = {
        "contract": ("contract.pdf", b"not a pdf", "application/pdf"),
        "invoice": ("invoice.pdf", (CASE_002 / "invoice.pdf").read_bytes(), "application/pdf"),
    }
    response = api.post("/api/check", files=files)

    assert response.status_code == 400
    assert "not a PDF" in response.json()["detail"]


@pytest.mark.parametrize("case_id", ["case_999", "../checker", "case_1"])
def test_unknown_case_is_refused(api, case_id):
    # 404 from the case handler, or 405 when "../" makes the URL miss the API
    # route and land on the built frontend: either way no check runs.
    assert api.post(f"/api/cases/{case_id}/check").status_code in (404, 405)


@pytest.mark.parametrize("case_id", ["../checker", "case_1", "case_001/../../checker", "case_999"])
def test_case_dir_accepts_only_existing_case_names(case_id):
    with pytest.raises(HTTPException) as error:
        case_dir(case_id)
    assert error.value.status_code == 404


def test_case_pdf_is_served(api):
    response = api.get("/api/cases/case_002/invoice.pdf")
    assert response.status_code == 200
    assert response.content.startswith(b"%PDF")


# --- Settings for a public deployment -------------------------------------------------


def test_health_and_config(api):
    assert api.get("/api/health").json() == {"status": "ok"}
    assert api.get("/api/config").json() == {"access_code_required": False, "max_pdf_mb": 10}


def test_access_code_protects_checks_only(api, monkeypatch):
    monkeypatch.setenv("DEMO_ACCESS_CODE", "s3cret")
    assert api.get("/api/config").json()["access_code_required"] is True

    assert api.post("/api/cases/case_002/check").status_code == 401
    assert api.post("/api/cases/case_002/check", headers={"X-Access-Code": "wrong"}).status_code == 401
    ok = api.post("/api/cases/case_002/check", headers={"X-Access-Code": "s3cret"})
    assert ok.status_code == 200 and ok.json()["verdict"] == "ISSUES FOUND"

    # Browsing stays open: the case list and the PDFs cost nothing.
    assert api.get("/api/cases").status_code == 200
    assert api.get("/api/cases/case_002/invoice.pdf").status_code == 200


def test_upload_needs_the_access_code_too(api, monkeypatch):
    monkeypatch.setenv("DEMO_ACCESS_CODE", "s3cret")
    files = {
        "contract": ("contract.pdf", (CASE_002 / "contract.pdf").read_bytes(), "application/pdf"),
        "invoice": ("invoice.pdf", (CASE_002 / "invoice.pdf").read_bytes(), "application/pdf"),
    }
    assert api.post("/api/check", files=files).status_code == 401


def test_upload_size_limit_is_configurable(api, monkeypatch):
    monkeypatch.setenv("MAX_PDF_MB", "0.01")  # about 10 KB; the test PDFs are larger
    files = {
        "contract": ("contract.pdf", (CASE_002 / "contract.pdf").read_bytes(), "application/pdf"),
        "invoice": ("invoice.pdf", (CASE_002 / "invoice.pdf").read_bytes(), "application/pdf"),
    }
    response = api.post("/api/check", files=files)
    assert response.status_code == 413
    assert "0.01 MB" in response.json()["detail"]


def test_api_key_is_read_from_parameter_store_when_not_set(monkeypatch):
    from checker import api as api_module

    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.setenv("ANTHROPIC_API_KEY_PARAMETER", "/tradedocchecker/anthropic-api-key")
    asked = []
    monkeypatch.setattr(api_module, "read_parameter", lambda name: asked.append(name) or "sk-from-ssm")

    api_module.configure_api_key()

    assert asked == ["/tradedocchecker/anthropic-api-key"]
    assert api_module.os.environ["ANTHROPIC_API_KEY"] == "sk-from-ssm"


def test_api_key_in_environment_wins(monkeypatch):
    from checker import api as api_module

    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-local")
    monkeypatch.setenv("ANTHROPIC_API_KEY_PARAMETER", "/x")
    monkeypatch.setattr(api_module, "read_parameter", lambda name: pytest.fail("should not read SSM"))

    api_module.configure_api_key()


def test_each_check_logs_one_line_without_document_contents(api, capsys):
    api.post("/api/cases/case_002/check")

    lines = [json.loads(l) for l in capsys.readouterr().out.splitlines() if l.startswith("{")]
    assert len(lines) == 1
    line = lines[0]
    assert line["event"] == "check" and line["source"] == "case_002"
    assert line["verdict"] == "ISSUES FOUND"
    assert line["market"] == "br"
    assert set(line) == {"event", "source", "market", "verdict", "counts", "model", "cost_usd", "seconds", "text_method"}
