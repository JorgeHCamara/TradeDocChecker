"""Tests for market profiles: Brazil keeps its original behavior, Canada gets its own rules."""

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from checker.api import app, get_client
from checker.checks import normalize_company, run_checks
from checker.extract import SYSTEM_PROMPT, extract
from checker.markets import BRAZIL, CANADA, get_market
from checker.schemas import ContractExtraction, InvoiceExtraction
from tests.fakes import recorded, replay_client
from tests.test_extract import api_response, expected_contract_json, fake_client

CASES = Path(__file__).parent.parent / "data" / "cases"


def build(case_id: str):
    expected = json.loads((CASES / case_id / "expected.json").read_text(encoding="utf-8"))
    wrap = lambda v: {name: {"value": x, "source": None} for name, x in v.items()}
    return (
        ContractExtraction.model_validate(wrap(expected["contract"])),
        InvoiceExtraction.model_validate(wrap(expected["invoice"])),
    )


def test_get_market():
    assert get_market(None) is BRAZIL
    assert get_market("ca") is CANADA
    with pytest.raises(ValueError, match="unknown market"):
        get_market("us")


# --- Brazil is unchanged --------------------------------------------------------------


def test_brazil_prompt_is_exactly_the_original():
    captured = {}
    extract(CASES / "case_001" / "contract.pdf", "contract", client=fake_client(api_response(expected_contract_json()), captured))
    assert captured["body"]["system"] == SYSTEM_PROMPT


def test_canada_prompt_adds_the_canadian_rules():
    captured = {}
    client = fake_client(api_response(expected_contract_json()), captured)
    extract(CASES / "case_001" / "contract.pdf", "contract", client=client, market=CANADA)
    system = captured["body"]["system"]
    assert system.startswith(SYSTEM_PROMPT)
    assert "French number format" in system and "Never guess" in system


# --- Canada's rules -------------------------------------------------------------------


def test_canola_bushels_use_the_canadian_weight():
    contract, invoice = build("case_039")  # canola invoiced in bushels
    canada = {r.name: r for r in run_checks(contract, invoice, market=CANADA)}
    brazil = {r.name: r for r in run_checks(contract, invoice, market=BRAZIL)}

    assert canada["quantity_within_tolerance"].status == "PASS"  # 50 lb per bushel
    # Brazil's profile has no canola, so it can't convert the bushels and asks for review.
    assert brazil["quantity_within_tolerance"].status == "REVIEW"
    assert "canola" in brazil["quantity_within_tolerance"].message


@pytest.mark.parametrize(
    "a, b",
    [
        ("Laurentian Grain Exports Ltée", "LAURENTIAN GRAIN EXPORTS"),
        ("Laurentian Grain Exports Ltée", "Laurentian Grain Exports Limitée"),
        ("Great Lakes Oilseeds Ltd.", "GREAT LAKES OILSEEDS LIMITED"),
    ],
)
def test_canadian_company_forms(a, b):
    assert normalize_company(a, CANADA.company_forms) == normalize_company(b, CANADA.company_forms)


def test_ltee_is_not_a_legal_form_in_brazil():
    assert normalize_company("Laurentian Grain Exports Ltée") != normalize_company("LAURENTIAN GRAIN EXPORTS")


def test_ambiguous_date_answer_key_expects_no_guess():
    expected = json.loads((CASES / "case_043" / "expected.json").read_text(encoding="utf-8"))
    assert expected["invoice"]["bill_of_lading_date"] is None
    assert expected["checks"]["bl_date_within_shipment_period"] == "REVIEW"
    contract, invoice = build("case_043")
    result = {r.name: r for r in run_checks(contract, invoice, market=CANADA)}
    assert result["bl_date_within_shipment_period"].message.startswith("Missing or unclear")


# --- API ------------------------------------------------------------------------------


@pytest.fixture
def api():
    fake = replay_client(recorded("recorded_contract.json"), recorded("recorded_invoice_case_002.json"))
    app.dependency_overrides[get_client] = lambda: fake
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_markets_endpoint(api):
    markets = api.get("/api/markets").json()
    assert [m["id"] for m in markets] == ["br", "ca"]
    assert "canola" in markets[1]["commodities"]


def test_cases_are_listed_per_market(api):
    canada = api.get("/api/cases", params={"market": "ca"}).json()
    brazil = api.get("/api/cases", params={"market": "br"}).json()
    assert len(canada) == 14 and {c["market"] for c in canada} == {"ca"}
    assert len(brazil) == 36 and {c["market"] for c in brazil} == {"br"}
    assert len(api.get("/api/cases").json()) == 50


def test_canadian_case_is_checked_with_the_canadian_profile(api, capsys):
    body = api.post("/api/cases/case_037/check").json()
    assert body["market"] == "ca"
    log = [json.loads(l) for l in capsys.readouterr().out.splitlines() if l.startswith("{")]
    assert log[-1]["market"] == "ca"


def test_upload_takes_a_market(api):
    files = {
        "contract": ("c.pdf", (CASES / "case_002" / "contract.pdf").read_bytes(), "application/pdf"),
        "invoice": ("i.pdf", (CASES / "case_002" / "invoice.pdf").read_bytes(), "application/pdf"),
    }
    assert api.post("/api/check", files=files, data={"market": "ca"}).json()["market"] == "ca"
    assert api.post("/api/check", files=files).json()["market"] == "br"  # default
    bad = api.post("/api/check", files=files, data={"market": "us"})
    assert bad.status_code == 400 and "unknown market" in bad.json()["detail"]
