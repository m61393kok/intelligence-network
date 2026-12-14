"""Acceptance tests for Global Markets and Trade Settlement (sandbox). Run: pytest backend/tests/test_global_markets_settlement.py"""
import hashlib
import hmac
import json
import os
import time
import uuid
from datetime import datetime, timedelta, timezone

import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv("/app/backend/.env")
B = "http://localhost:8001/api"
PAY = {"Authorization": "Bearer test_pay_token"}
ADMIN = {"Authorization": "Bearer test_admin_token"}
FREE = {"Authorization": "Bearer test_free_token"}
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
ALLOWED = {"Live", "Delayed", "End of Day", "Official Reference", "Indicative", "Evaluated", "Historical", "Stale", "Unavailable"}


def key():
    return f"pytest-{uuid.uuid4().hex}"


@pytest.fixture(scope="module", autouse=True)
def approved_org():
    org = db.ts_orgs.find_one({"member_ids": "test-pay-user"})
    if not org:
        r = requests.post(f"{B}/ts/org", headers=PAY, json={"legal_name": "Pytest Trading Ltd", "registration_number": "RC-PYTEST",
                          "jurisdiction": "NG", "customer_type": "business", "address": "1 Test Road, Lagos"})
        assert r.status_code == 200, r.text
        org = r.json()
    requests.post(f"{B}/ts/admin/orgs/{org['org_id']}/kyb", headers=ADMIN, json={"decision": "approved", "sanctions": "clear", "pep": "clear",
                  "jurisdiction_verified": True, "provider_entity_approved": True})
    return org


def wait_status(pid, want, timeout=25):
    for _ in range(timeout):
        p = db.ts_payments.find_one({"payment_id": pid})
        if p["status"] in want:
            return p
        time.sleep(1)
    return db.ts_payments.find_one({"payment_id": pid})


def quote(**kw):
    body = {"funding_currency": "USD", "target_currency": "EUR", "amount_minor": 100000, "purpose": "treasury_conversion", **kw}
    return requests.post(f"{B}/ts/quotes", headers=PAY, json=body)


def supplier_payment(amount_minor, account="12345678"):
    b = requests.post(f"{B}/ts/beneficiaries", headers=PAY, json={"name": "Shenzhen Parts Co", "country": "CN", "currency": "CNY", "bank_name": "Bank of China",
                      "account_number": account, "swift_bic": "BKCHCNBJ", "address": "88 Industrial Rd, Shenzhen"}).json()
    inv = requests.post(f"{B}/ts/invoices", headers=PAY, files={"file": ("inv.pdf", b"%PDF-1.4 test invoice", "application/pdf")}).json()
    q = quote(target_currency="CNY", amount_minor=amount_minor, purpose="goods_import", route_id="sbx-bank", destination="CN", delivery="payout").json()
    r = requests.post(f"{B}/ts/quotes/{q['quote_id']}/accept", headers=PAY, json={"idempotency_key": key(), "beneficiary_id": b["beneficiary_id"], "invoice_id": inv["invoice_id"]})
    assert r.status_code == 200, r.text
    return r.json()


# ---- Global Markets ----

def test_roster_complete_no_duplicates_and_canonical_profiles():
    r = requests.get(f"{B}/gm/admin/roster-check", headers=ADMIN).json()
    assert r["expected"] == r["present"] == 190 and not r["missing"] and not r["duplicates"] and not r["unexpected"]
    assert r["australia_canonical_records"] == 1 and r["kush_in_country_table"] == 0 and r["kush_profile"] == 1
    assert requests.get(f"{B}/gm/resolve/australia", headers=PAY).json() == {"kind": "country", "slug": "au"}
    assert requests.get(f"{B}/gm/resolve/AUS", headers=PAY).json()["slug"] == "au"
    kush = requests.get(f"{B}/gm/resolve/kingdom-of-kush", headers=PAY).json()
    org = requests.get(f"{B}/gm/org/{kush['app_id']}", headers=PAY).json()
    assert org["label"] == "Organization profile" and org["official_codes"] is None and org["payment_jurisdiction"] is None


def test_country_page_sources_timestamps_and_statuses():
    d = requests.get(f"{B}/gm/countries/au", headers=PAY, timeout=60).json()
    s = d["sections"]
    items = s["equities"]["instruments"] + s["fx"]["pairs"] + s["economics"]["indicators"] + s["economics"]["commodities"]
    assert items
    for i in items:
        assert i["status"] in ALLOWED and i["source"]
        assert i.get("as_of") or i.get("period")
    statuses = {i["status"] for i in items}
    assert statuses & {"Delayed", "End of Day", "Stale", "Live"}, statuses
    gaps = s["company_data"]["gaps"] + s["debt"]["gaps"] + s["fx"]["gaps"]
    assert all(g["status"] == "Unavailable" for g in gaps) and gaps
    assert d["demo_data"] is False


def test_stale_value_exists_somewhere():
    found = False
    for slug in ("au", "ng", "gb", "jp"):
        d = requests.get(f"{B}/gm/countries/{slug}", headers=PAY, timeout=60).json()
        if any(i["status"] == "Stale" for i in d["sections"]["economics"]["indicators"]):
            found = True
            break
    assert found


# ---- Trade Settlement ----

def test_access_rules():
    assert requests.post(f"{B}/ts/eligibility", headers=FREE, json={}).status_code in (403, 422)
    assert requests.get(f"{B}/ts/admin/overview", headers=PAY).status_code == 403


def test_unsupported_routes_rejected_server_side():
    assert quote(route_id="sbx-fx", destination="US").status_code == 422
    r = quote(route_id="papss", funding_currency="NGN", target_currency="GHS", destination="GH")
    assert r.status_code == 422 and "Partner Onboarding" in json.dumps(r.json())


def test_fx_purchase_quote_to_settlement():
    q = quote().json()
    assert q["simulated"] and q["total_debit_minor"] == q["amount_minor"] + sum(f["amount_minor"] for f in q["fees"])
    assert "indicative" in q["indicative_reference"]["source"].lower()
    p = requests.post(f"{B}/ts/quotes/{q['quote_id']}/accept", headers=PAY, json={"idempotency_key": key()}).json()
    p = wait_status(p["payment_id"], {"settled"})
    assert p["status"] == "settled" and [m["stage"] for m in p["milestones"]][-1] == "settled" and p["environment"] == "sandbox"


def test_expired_quote_requires_fresh_quote():
    q = quote().json()
    db.ts_quotes.update_one({"quote_id": q["quote_id"]}, {"$set": {"expires_at": (datetime.now(timezone.utc) - timedelta(seconds=1)).isoformat()}})
    r = requests.post(f"{B}/ts/quotes/{q['quote_id']}/accept", headers=PAY, json={"idempotency_key": key()})
    assert r.status_code == 409


def test_duplicate_submission_is_idempotent():
    q = quote().json()
    k = key()
    a = requests.post(f"{B}/ts/quotes/{q['quote_id']}/accept", headers=PAY, json={"idempotency_key": k}).json()
    b = requests.post(f"{B}/ts/quotes/{q['quote_id']}/accept", headers=PAY, json={"idempotency_key": k}).json()
    assert a["payment_id"] == b["payment_id"] and b["idempotent_replay"]
    assert db.ts_sandbox_ledger.count_documents({"idempotency_key": k}) == 1


def test_supplier_payment_settles_with_invoice_and_credit_confirmation():
    p = wait_status(supplier_payment(250000)["payment_id"], {"settled"})
    assert p["status"] == "settled" and p["invoice_id"]
    assert any(m.get("beneficiary_credit_confirmation") for m in p["milestones"])


def test_held_and_returned_payments():
    held = wait_status(supplier_payment(250013)["payment_id"], {"held"})
    assert held["status"] == "held"
    ret = wait_status(supplier_payment(250066)["payment_id"], {"returned"})
    assert ret["status"] == "returned" and db.ts_recon_queue.find_one({"payment_id": ret["payment_id"], "type": "returned_payment"})


def test_timeout_reconciles_before_retry():
    q = quote(amount_minor=100040).json()
    k = key()
    p = requests.post(f"{B}/ts/quotes/{q['quote_id']}/accept", headers=PAY, json={"idempotency_key": k}).json()
    assert p["status"] == "submission_unknown"
    again = requests.post(f"{B}/ts/quotes/{q['quote_id']}/accept", headers=PAY, json={"idempotency_key": k}).json()
    assert again["reconciled"] and again["status"] == "submitted"
    assert db.ts_sandbox_ledger.count_documents({"idempotency_key": k}) == 1


def _signed(evt):
    body = json.dumps(evt).encode()
    sig = hmac.new(os.environ["TS_SANDBOX_WEBHOOK_SECRET"].encode(), body, hashlib.sha256).hexdigest()
    return requests.post(f"{B}/ts/webhooks/sandbox", data=body, headers={"x-sandbox-signature": sig, "Content-Type": "application/json"})


def test_webhook_signature_duplicates_and_out_of_order():
    p = wait_status(supplier_payment(250000)["payment_id"], {"settled"})
    assert requests.post(f"{B}/ts/webhooks/sandbox", data=b"{}", headers={"x-sandbox-signature": "bad"}).status_code == 401
    evt = {"event_id": "evt_pytest_" + uuid.uuid4().hex, "provider_ref": p["provider_ref"], "status": "processing", "occurred_at": datetime.now(timezone.utc).isoformat()}
    assert _signed(evt).json() == {"ignored_status": True}
    assert _signed(evt).json() == {"duplicate": True}
    assert db.ts_payments.find_one({"payment_id": p["payment_id"]})["status"] == "settled"
    assert _signed({**evt, "event_id": "evt_pytest_" + uuid.uuid4().hex, "provider_ref": "SBX-UNKNOWN"}).json() == {"unmatched": True}


def test_declined_card_and_card_checkout():
    assert requests.post(f"{B}/ts/test/declined-card", headers=ADMIN).json()["declined"] is True
    q = quote(route_id="stripe-card", target_currency="EUR", amount_minor=20000).json()
    p = requests.post(f"{B}/ts/quotes/{q['quote_id']}/accept", headers=PAY, json={"idempotency_key": key()}).json()
    assert p["status"] == "awaiting_card_funding"
    s = requests.post(f"{B}/ts/payments/{p['payment_id']}/card-checkout", headers=PAY)
    assert s.status_code == 200 and "checkout.stripe.com" in s.json()["checkout_url"]


def test_virtual_card_issue_and_limit():
    c = requests.post(f"{B}/ts/cards", headers=PAY, json={"usage": "reusable", "currency": "USD", "spend_limit_minor": 10000,
                      "expires_in_days": 30, "purpose": "software_licences", "merchant": "Cloud Vendor Inc"}).json()
    assert c["simulated"] and c["masked_pan"].startswith("••••")
    assert requests.post(f"{B}/ts/cards/{c['card_id']}/simulate-charge", headers=PAY, json={"amount_minor": 5000}).status_code == 200
    assert requests.post(f"{B}/ts/cards/{c['card_id']}/simulate-charge", headers=PAY, json={"amount_minor": 6000}).status_code == 402


def test_live_activation_guard():
    assert requests.put(f"{B}/ts/admin/routes/sbx-fx", headers=ADMIN, json={"status": "Live", "activation": {k: True for k in
                        ["production_credentials", "corridor_support", "licensing_legal_review", "compliance_workflows", "e2e_partner_testing"]}}).status_code == 400
    assert requests.put(f"{B}/ts/admin/routes/papss", headers=ADMIN, json={"status": "Live"}).status_code == 400
    assert all(p["environment"] == "sandbox" for p in db.ts_payments.find({}, {"environment": 1}))
