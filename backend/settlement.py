import asyncio
import hashlib
import hmac
import json
import logging
import os
import secrets
import uuid
from datetime import datetime, timezone, timedelta
from decimal import Decimal, ROUND_DOWN
from typing import List, Literal, Optional

import stripe
from cryptography.fernet import Fernet
from fastapi import Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel, Field
from pymongo.errors import DuplicateKeyError

import media
from global_markets import ROSTER, MINOR_UNITS, KUSH_ID, ecb_rates
from server import api_router, db, User, require_auth, require_admin, get_access, public_base

logger = logging.getLogger(__name__)

AFRICA = sorted(e["iso2"] for e in ROSTER["entries"] if e["region_code"] == "002")
ALL_DEST = sorted({e["iso2"] for e in ROSTER["entries"]} | {"US", "CA", "BR", "MX", "AE"})
PURPOSES = ["goods_import", "services", "freight_logistics", "software_licences", "professional_fees", "treasury_conversion",
            "public_procurement", "travel_expenses"]
CUSTOMER_TYPES = ["business", "institution", "public_sector"]
CHECKLIST = ["production_credentials", "corridor_support", "licensing_legal_review", "compliance_workflows", "e2e_partner_testing"]
SANDBOX = "Sandbox Provider (SIMULATED — no real money moves)"
PAPSS_CCY = ["NGN", "GHS", "KES", "XOF", "XAF", "GMD", "GNF", "LRD", "SLE", "ZMW", "MWK", "RWF", "EGP", "MAD"]
STAGES = ["quote_accepted", "compliance_review", "funded", "submitted", "processing", "paid_out", "settled"]
RANK = {s: i for i, s in enumerate(STAGES)}
NEGATIVE = {"failed", "cancelled", "returned", "refunded", "chargeback", "declined"}


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _iso() -> str:
    return _now().isoformat()


def minor(ccy: str) -> int:
    return MINOR_UNITS.get(ccy, 2)


def to_major(amount_minor: int, ccy: str) -> str:
    return str((Decimal(amount_minor) / (Decimal(10) ** minor(ccy))).quantize(Decimal(1).scaleb(-minor(ccy))))


def _route(rid, provider, method, origins, dests, fund_ccy, pay_ccy, status, funding=("bank_transfer", "partner_balance"),
           types=CUSTOMER_TYPES, purposes=PURPOSES, max_major=250000, note=""):
    return {"route_id": rid, "provider": provider, "method": method, "origin_countries": origins, "destination_countries": dests,
            "customer_types": list(types), "purposes": list(purposes), "funding_currencies": fund_ccy, "payout_currencies": pay_ccy,
            "funding_methods": list(funding), "min_major": 10, "max_major": max_major, "status": status,
            "activation": {k: False for k in CHECKLIST}, "note": note}


SEED_ROUTES = [
    _route("sbx-fx", SANDBOX, "fx_conversion", AFRICA, AFRICA, ["USD", "EUR", "GBP", "ZAR", "NGN", "KES", "GHS", "EGP", "MAD", "XOF", "XAF"],
           ["USD", "EUR", "GBP", "CNY", "JPY", "ZAR", "AED", "INR", "CHF"], "Sandbox", note="Conversion into a partner-held balance"),
    _route("sbx-bank", SANDBOX, "bank_payout", AFRICA, ALL_DEST, ["USD", "EUR", "GBP", "ZAR", "NGN", "KES", "GHS", "EGP"],
           ["USD", "EUR", "GBP", "CNY", "JPY", "ZAR", "AED", "INR", "CHF", "AUD", "CAD"], "Sandbox", note="Correspondent bank transfer (simulated)"),
    _route("papss", "PAPSS via approved participant bank (not contracted)", "papss", AFRICA, AFRICA, PAPSS_CCY, PAPSS_CCY,
           "Partner Onboarding", types=["business", "institution"], max_major=500000, note="African local-currency corridors"),
    _route("visa-direct", "Visa Direct via approved provider (not contracted)", "visa_direct", AFRICA, ALL_DEST, ["USD", "EUR", "ZAR", "NGN", "KES"],
           ["USD", "EUR", "GBP", "ZAR", "KES", "NGN"], "Partner Onboarding", max_major=50000, note="Push to eligible card, bank or wallet"),
    _route("mc-move", "Mastercard Move via approved provider (not contracted)", "mastercard_move", AFRICA, ALL_DEST, ["USD", "EUR", "ZAR"],
           ["USD", "EUR", "GBP", "ZAR"], "Partner Onboarding", max_major=50000),
    _route("stripe-card", "Stripe (test mode) — hosted card collection, 3-D Secure", "card_funding", AFRICA + ["US"], ALL_DEST, ["USD", "EUR", "GBP"],
           ["USD", "EUR", "GBP", "CNY", "JPY", "ZAR", "AED", "INR", "CHF", "AUD", "CAD"], "Sandbox", funding=("card",), max_major=10000,
           note="Card funding of an FX purchase; card-funded transfers need issuer/program approval before Live"),
    _route("sbx-vcard", "Sandbox Issuer (SIMULATED virtual cards)", "virtual_card", AFRICA, ALL_DEST, ["USD", "EUR"], ["USD", "EUR"],
           "Sandbox", funding=("partner_balance",), types=["business", "institution"], max_major=25000,
           note="Real issuance requires a contracted issuer or program manager"),
    _route("unionpay", "UnionPay program (not confirmed)", "card_payout", AFRICA, ["CN", "HK"], ["USD"], ["CNY"], "Unavailable"),
    _route("amex", "American Express program (not confirmed)", "card_payout", AFRICA, ALL_DEST, ["USD"], ["USD"], "Unavailable"),
]
ACTIVATION_NEEDS = {
    "sbx-fx": "Contract with an authorized FX provider (e.g. Currencycloud, Wise Platform, Flutterwave): production API keys, executable-quote entitlement per corridor, custody/safeguarding of partner-held balances, licence for each jurisdiction.",
    "sbx-bank": "Licensed payout partner with correspondent banking: production keys, corridor list, Travel-Rule originator/beneficiary data spec, return-reason codes, settlement-report webhook.",
    "papss": "Onboarding through a PAPSS participant (commercial bank or central-bank-approved PSP): participant agreement, ISO 20022 message access, supported corridor list.",
    "visa-direct": "Visa Direct originator via an approved acquirer/provider: program approval, project ID, mutual-TLS certificates, OCT eligibility for card-funded pulls.",
    "mc-move": "Mastercard Move via an approved transfer provider: program approval, partner ID, signing keys, corridor coverage.",
    "stripe-card": "Stripe live keys, approval for FX/remittance use-case, card-funded transfer permission under network rules; 3-D Secure already handled by Stripe Checkout.",
    "sbx-vcard": "Contracted issuer or program manager (e.g. Stripe Issuing, Marqeta, Union54): BIN sponsor, program approval, PCI-compliant card-detail display (issuer-hosted).",
    "unionpay": "Confirmed UnionPay International program and corridor.", "amex": "Confirmed American Express program and corridor.",
}


class OrgRequest(BaseModel):
    legal_name: str = Field(..., min_length=2, max_length=160)
    registration_number: str = Field(..., min_length=2, max_length=60)
    jurisdiction: str = Field(..., min_length=2, max_length=2)
    customer_type: Literal["business", "institution", "public_sector"]
    address: str = Field(..., min_length=5, max_length=300)
    beneficial_owners: List[dict] = Field(default_factory=list, max_length=10)
    org_profile_id: Optional[str] = None


class EligibilityRequest(BaseModel):
    origin: str
    destination: str
    customer_type: Literal["business", "institution", "public_sector"]
    funding_currency: str
    payout_currency: str
    purpose: str
    amount_minor: int = Field(..., gt=0)
    funding_method: str = "bank_transfer"
    method: Optional[str] = None


class QuoteRequest(BaseModel):
    funding_currency: str
    target_currency: str
    amount_minor: int = Field(..., gt=0)
    purpose: str
    route_id: str = "sbx-fx"
    destination: Optional[str] = None
    delivery: Literal["balance", "payout"] = "balance"


class AcceptRequest(BaseModel):
    idempotency_key: str = Field(..., min_length=8, max_length=80)
    beneficiary_id: Optional[str] = None
    invoice_id: Optional[str] = None


class BeneficiaryRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=140)
    country: str = Field(..., min_length=2, max_length=2)
    currency: str = Field(..., min_length=3, max_length=3)
    bank_name: str = Field(..., min_length=2, max_length=140)
    account_number: str = Field(..., min_length=4, max_length=34)
    swift_bic: Optional[str] = Field(None, max_length=11)
    address: str = Field(..., min_length=5, max_length=300)


class CardRequest(BaseModel):
    usage: Literal["single_use", "reusable"]
    currency: Literal["USD", "EUR"]
    spend_limit_minor: int = Field(..., gt=0)
    expires_in_days: int = Field(30, ge=1, le=365)
    purpose: str
    merchant: str = Field(..., min_length=2, max_length=120)


# ---- setup & helpers ----

@api_router.on_event("startup")
async def migrate_settlement():
    await db.ts_routes.create_index("route_id", unique=True)
    await db.ts_payments.create_index([("org_id", 1), ("idempotency_key", 1)], unique=True)
    await db.ts_events.create_index("event_id", unique=True)
    await db.ts_sandbox_ledger.create_index("idempotency_key", unique=True)
    for r in SEED_ROUTES:
        await db.ts_routes.update_one({"route_id": r["route_id"]}, {"$setOnInsert": r}, upsert=True)
    await db.ts_settings.update_one({"id": "global"}, {"$setOnInsert": {"id": "global", "dual_approval": False,
                                                                       "dual_approval_threshold_major": 10000}}, upsert=True)
    await db.schema_migrations.update_one({"id": "trade_settlement_v1"}, {"$set": {"id": "trade_settlement_v1", "applied_at": _iso()}}, upsert=True)


def _fernet() -> Fernet:
    return Fernet(os.environ["TS_DOC_KEY"].encode())


async def audit(user_id: str, action: str, target: str, **extra):
    await db.ts_access_log.insert_one({"user_id": user_id, "action": action, "target": target, "at": _iso(), **extra})


async def ts_member(user: User = Depends(require_auth)) -> User:
    if not (await get_access(user))["has_vault_access"]:
        raise HTTPException(403, "Trade Settlement is for paying members")
    return user


async def my_org(user: User, approved: bool = True) -> dict:
    org = await db.ts_orgs.find_one({"member_ids": user.user_id}, {"_id": 0})
    if not org:
        raise HTTPException(400, "Register your organization first")
    if approved and org["kyb_status"] != "approved":
        raise HTTPException(403, "Your organization must pass KYB before transacting")
    return org


def check_route(r: dict, req: EligibilityRequest, live_env: bool = False) -> list:
    reasons = []
    if req.origin not in r["origin_countries"]:
        reasons.append(f"origin {req.origin} not covered")
    if req.destination not in r["destination_countries"]:
        reasons.append(f"destination {req.destination} not covered")
    if req.customer_type not in r["customer_types"]:
        reasons.append(f"customer type {req.customer_type} not supported")
    if req.funding_currency not in r["funding_currencies"]:
        reasons.append(f"funding currency {req.funding_currency} not supported")
    if req.payout_currency not in r["payout_currencies"]:
        reasons.append(f"payout currency {req.payout_currency} not supported")
    if req.purpose not in r["purposes"]:
        reasons.append(f"purpose {req.purpose} not supported")
    if req.funding_method not in r["funding_methods"]:
        reasons.append(f"funding method {req.funding_method} not supported")
    major = Decimal(req.amount_minor) / (Decimal(10) ** minor(req.funding_currency))
    if not (r["min_major"] <= major <= r["max_major"]):
        reasons.append(f"amount outside {r['min_major']}–{r['max_major']} {req.funding_currency}")
    if r["status"] in ("Partner Onboarding", "Unavailable"):
        reasons.append(f"route status is {r['status']}")
    if r["status"] == "Live" and not all(r["activation"].values()):
        reasons.append("live activation checklist incomplete")
    return reasons


async def enforce(req: EligibilityRequest, route_id: str) -> dict:
    r = await db.ts_routes.find_one({"route_id": route_id}, {"_id": 0})
    if not r:
        raise HTTPException(404, "Unknown route")
    reasons = check_route(r, req)
    if reasons:
        raise HTTPException(422, {"message": "Route not eligible", "reasons": reasons})
    return r


async def sandbox_rate(src: str, dst: str) -> tuple:
    ecb = await ecb_rates()
    rates = {**ecb["rates"], "EUR": 1.0}
    if src in rates and dst in rates:
        return rates[dst] / rates[src], ecb["date"], "ECB reference (indicative, not executable)"
    if src not in rates or dst not in rates:
        table = {"NGN": 1650.0, "KES": 140.0, "GHS": 16.5, "EGP": 52.0, "MAD": 10.8, "XOF": 655.957, "XAF": 655.957, "AED": 3.97}
        rates = {**{k: v * rates.get("USD", 1.08) for k, v in table.items() if k not in rates}, **rates}
    if src not in rates or dst not in rates:
        raise HTTPException(422, "No sandbox rate for this pair")
    return rates[dst] / rates[src], None, "Sandbox placeholder rate — no official reference for this currency (SIMULATED)"


# ---- endpoints: org / KYB ----

@api_router.get("/ts/meta")
async def ts_meta(user: User = Depends(require_auth)):
    access = await get_access(user)
    org = await db.ts_orgs.find_one({"member_ids": user.user_id}, {"_id": 0})
    return {"has_access": access["has_vault_access"], "is_admin": access["is_admin"], "org": org, "purposes": PURPOSES,
            "customer_types": CUSTOMER_TYPES, "africa": AFRICA, "destinations": ALL_DEST, "environment": "sandbox",
            "stripe_mode": "test" if (stripe.api_key or "").startswith(("sk_test", "rk_test")) or not (stripe.api_key or "").startswith("sk_live") else "live"}


@api_router.post("/ts/org")
async def register_org(req: OrgRequest, user: User = Depends(ts_member)):
    if await db.ts_orgs.find_one({"member_ids": user.user_id}):
        raise HTTPException(409, "You already belong to an organization")
    juris = {e["iso2"] for e in ROSTER["entries"]} | {"US"}
    if req.org_profile_id and req.org_profile_id != KUSH_ID:
        raise HTTPException(400, "Unknown organization profile")
    if req.jurisdiction.upper() not in juris:
        raise HTTPException(400, "Jurisdiction must be an ISO 3166 country where the entity is legally registered")
    org = {"org_id": str(uuid.uuid4()), **req.model_dump(), "jurisdiction": req.jurisdiction.upper(), "owner_id": user.user_id,
           "member_ids": [user.user_id], "approver_ids": [user.user_id], "kyb_status": "in_review",
           "screening": {"sanctions": "pending", "pep": "pending"}, "jurisdiction_verified": False,
           "provider_entity_approved": False, "created_at": _iso(), "environment": "sandbox"}
    await db.ts_orgs.insert_one(org)
    await audit(user.user_id, "org.register", org["org_id"])
    org.pop("_id", None)
    return org


class KybDecision(BaseModel):
    decision: Literal["approved", "rejected", "in_review"]
    sanctions: Literal["clear", "hit", "pending"]
    pep: Literal["clear", "hit", "pending"]
    jurisdiction_verified: bool
    provider_entity_approved: bool
    note: str = Field("", max_length=300)


@api_router.post("/ts/admin/orgs/{org_id}/kyb")
async def kyb_decide(org_id: str, req: KybDecision, user: User = Depends(require_admin)):
    org = await db.ts_orgs.find_one({"org_id": org_id}, {"_id": 0})
    if not org:
        raise HTTPException(404, "Organization not found")
    if req.decision == "approved":
        if req.sanctions != "clear" or req.pep != "clear":
            raise HTTPException(400, "Approval needs completed, clear sanctions and PEP screening — route hits to manual review")
        if not (req.jurisdiction_verified and req.provider_entity_approved):
            raise HTTPException(400, "Approval needs a verified jurisdiction and provider-approved legal entity")
    await db.ts_orgs.update_one({"org_id": org_id}, {"$set": {"kyb_status": req.decision, "screening": {"sanctions": req.sanctions, "pep": req.pep},
        "jurisdiction_verified": req.jurisdiction_verified, "provider_entity_approved": req.provider_entity_approved,
        "kyb_note": req.note, "kyb_decided_by": user.user_id, "kyb_decided_at": _iso()}})
    await audit(user.user_id, "kyb.decide", org_id, decision=req.decision)
    return {"ok": True}


# ---- eligibility, quotes ----

@api_router.get("/ts/routes")
async def list_routes(user: User = Depends(require_auth)):
    return {"routes": await db.ts_routes.find({}, {"_id": 0}).to_list(100), "activation_needs": ACTIVATION_NEEDS}


@api_router.post("/ts/eligibility")
async def eligibility(req: EligibilityRequest, user: User = Depends(ts_member)):
    routes = await db.ts_routes.find({} if not req.method else {"method": req.method}, {"_id": 0}).to_list(100)
    out = [{"route_id": r["route_id"], "provider": r["provider"], "method": r["method"], "status": r["status"],
            "eligible": not (why := check_route(r, req)), "reasons": why} for r in routes]
    return {"supported": any(o["eligible"] for o in out), "routes": out}


@api_router.post("/ts/quotes")
async def create_quote(req: QuoteRequest, user: User = Depends(ts_member)):
    org = await my_org(user)
    dest = (req.destination or org["jurisdiction"]).upper()
    elig = EligibilityRequest(origin=org["jurisdiction"], destination=dest, customer_type=org["customer_type"],
                              funding_currency=req.funding_currency, payout_currency=req.target_currency, purpose=req.purpose,
                              amount_minor=req.amount_minor, funding_method="card" if req.route_id == "stripe-card" else "bank_transfer")
    route = await enforce(elig, req.route_id)
    mid, ref_date, ref_source = await sandbox_rate(req.funding_currency, req.target_currency)
    spread = Decimal("0.0075")
    rate = Decimal(str(mid)) * (1 - spread)
    fx_fee = (Decimal(req.amount_minor) * Decimal("0.003")).quantize(Decimal(1))
    fixed_fee = 5 * 10 ** minor(req.funding_currency)
    total = req.amount_minor + int(fx_fee) + fixed_fee
    tgt = (Decimal(req.amount_minor) / (Decimal(10) ** minor(req.funding_currency)) * rate * (Decimal(10) ** minor(req.target_currency))).to_integral_value(ROUND_DOWN)
    q = {"quote_id": str(uuid.uuid4()), "org_id": org["org_id"], "user_id": user.user_id, "route_id": route["route_id"],
         "provider": route["provider"], "method": route["method"], "funding_currency": req.funding_currency,
         "target_currency": req.target_currency, "amount_minor": req.amount_minor, "rate": str(rate.quantize(Decimal("0.00000001"))),
         "spread_bps": 75, "fees": [{"label": "FX fee (0.30%)", "amount_minor": int(fx_fee)}, {"label": "Transfer fee", "amount_minor": fixed_fee}],
         "total_debit_minor": total, "target_amount_minor": int(tgt), "purpose": req.purpose, "destination": dest, "delivery": req.delivery,
         "expected_delivery": (_now() + timedelta(days=1 if req.delivery == "balance" else 2)).date().isoformat(),
         "created_at": _iso(), "expires_at": (_now() + timedelta(seconds=60)).isoformat(), "environment": "sandbox", "simulated": True,
         "indicative_reference": {"rate": round(mid, 8), "source": ref_source, "as_of": ref_date or "n/a"}}
    await db.ts_quotes.insert_one(q)
    q.pop("_id", None)
    return q


# ---- beneficiaries & invoices ----

@api_router.post("/ts/beneficiaries")
async def add_beneficiary(req: BeneficiaryRequest, user: User = Depends(ts_member)):
    org = await my_org(user)
    acct = req.account_number.replace(" ", "")
    b = {"beneficiary_id": str(uuid.uuid4()), "org_id": org["org_id"], **req.model_dump(exclude={"account_number"}),
         "country": req.country.upper(), "currency": req.currency.upper(), "account_token": _fernet().encrypt(acct.encode()).decode(),
         "account_masked": "•••• " + acct[-4:], "verification": "failed" if set(acct) == {"0"} else "verified",
         "verification_source": SANDBOX, "created_at": _iso()}
    await db.ts_beneficiaries.insert_one(b)
    await audit(user.user_id, "beneficiary.add", b["beneficiary_id"])
    return {k: v for k, v in b.items() if k not in ("_id", "account_token")}


@api_router.get("/ts/beneficiaries")
async def list_beneficiaries(user: User = Depends(ts_member)):
    org = await my_org(user, approved=False)
    return {"beneficiaries": await db.ts_beneficiaries.find({"org_id": org["org_id"]}, {"_id": 0, "account_token": 0}).to_list(200)}


@api_router.post("/ts/invoices")
async def upload_invoice(file: UploadFile = File(...), reference: str = Form(""), user: User = Depends(ts_member)):
    org = await my_org(user)
    if file.content_type not in ("application/pdf", "image/png", "image/jpeg"):
        raise HTTPException(400, "Upload a PDF, PNG or JPEG invoice")
    data = await file.read()
    if len(data) > 10 * 1024 * 1024:
        raise HTTPException(413, "Invoice must be under 10 MB")
    inv_id = str(uuid.uuid4())
    path = f"trade-settlement/{org['org_id']}/invoices/{inv_id}.enc"
    await asyncio.to_thread(media.put_object, path, _fernet().encrypt(data), "application/octet-stream")
    doc = {"invoice_id": inv_id, "org_id": org["org_id"], "filename": file.filename[:120], "content_type": file.content_type,
           "size": len(data), "sha256": hashlib.sha256(data).hexdigest(), "storage_path": path, "reference": reference[:80],
           "uploaded_by": user.user_id, "created_at": _iso()}
    await db.ts_invoices.insert_one(doc)
    await audit(user.user_id, "invoice.upload", inv_id)
    return {k: v for k, v in doc.items() if k not in ("_id", "storage_path")}


@api_router.get("/ts/invoices/{invoice_id}")
async def download_invoice(invoice_id: str, user: User = Depends(require_auth)):
    inv = await db.ts_invoices.find_one({"invoice_id": invoice_id}, {"_id": 0})
    access = await get_access(user)
    org = await db.ts_orgs.find_one({"member_ids": user.user_id}, {"_id": 0, "org_id": 1})
    if not inv or not (access["is_admin"] or (org and org["org_id"] == inv["org_id"])):
        raise HTTPException(404, "Invoice not found")
    data, _ = await asyncio.to_thread(media.get_object, inv["storage_path"])
    await audit(user.user_id, "invoice.download", invoice_id)
    return Response(_fernet().decrypt(data), media_type=inv["content_type"],
                    headers={"Content-Disposition": f'attachment; filename="{inv["filename"]}"', "Cache-Control": "private, no-store"})


# ---- payments ----

def _milestone(stage: str, at: Optional[str] = None, **extra) -> dict:
    return {"stage": stage, "at": at or _iso(), **extra}


async def sandbox_submit(payment: dict) -> dict:
    """Simulated provider. Magic amounts (minor-unit remainder): .13 hold, .66 return after payout, .40 submission timeout."""
    cents = payment["amount_minor"] % 100
    entry = {"idempotency_key": payment["idempotency_key"], "provider_ref": "SBX-" + secrets.token_hex(5).upper(),
             "payment_id": payment["payment_id"], "created_at": _iso()}
    try:
        await db.ts_sandbox_ledger.insert_one(entry)
    except DuplicateKeyError:
        entry = await db.ts_sandbox_ledger.find_one({"idempotency_key": payment["idempotency_key"]}, {"_id": 0})
        return {"provider_ref": entry["provider_ref"], "duplicate": True}
    if cents == 40:
        raise TimeoutError("sandbox provider did not respond")
    return {"provider_ref": entry["provider_ref"], "scenario": {13: "hold", 66: "return"}.get(cents)}


def sign(body: bytes) -> str:
    return hmac.new(os.environ["TS_SANDBOX_WEBHOOK_SECRET"].encode(), body, hashlib.sha256).hexdigest()


async def emit(provider_ref: str, status: str, delay: float = 0, **extra):
    await asyncio.sleep(delay)
    evt = {"event_id": "evt_" + secrets.token_hex(8), "provider_ref": provider_ref, "status": status,
           "occurred_at": _iso(), **extra}
    await ingest_event(evt)


async def simulate(provider_ref: str, scenario: Optional[str], beneficiary_ok: bool):
    await emit(provider_ref, "processing", 2)
    if scenario == "hold":
        await emit(provider_ref, "held", 1, reason="Manual compliance review requested by provider")
        return
    if not beneficiary_ok:
        await emit(provider_ref, "failed", 2, reason="Beneficiary account could not be credited")
        return
    await emit(provider_ref, "paid_out", 2, beneficiary_credit_confirmation="SBX-CREDIT-" + secrets.token_hex(3).upper())
    if scenario == "return":
        await emit(provider_ref, "returned", 2, reason="AC04 Closed account (simulated return)")
        return
    await emit(provider_ref, "settled", 2, settlement_ref="SBX-STL-" + secrets.token_hex(3).upper())


async def ingest_event(evt: dict) -> dict:
    try:
        await db.ts_events.insert_one({**evt, "received_at": _iso()})
    except DuplicateKeyError:
        return {"duplicate": True}
    p = await db.ts_payments.find_one({"provider_ref": evt.get("provider_ref")}, {"_id": 0})
    if not p:
        await db.ts_recon_queue.insert_one({"item_id": str(uuid.uuid4()), "type": "unmatched_event", "event": evt, "status": "open", "created_at": _iso()})
        return {"unmatched": True}
    st = evt["status"]
    m = _milestone(st, evt.get("occurred_at"), **{k: v for k, v in evt.items() if k not in ("event_id", "provider_ref", "status", "occurred_at")})
    if st in NEGATIVE or st == "held":
        update = {"status": st, "updated_at": _iso()}
    elif st in RANK and (p["status"] not in RANK or RANK[st] > RANK[p["status"]]) and p["status"] not in NEGATIVE:
        update = {"status": st, "updated_at": _iso()}
    else:
        await db.ts_payments.update_one({"payment_id": p["payment_id"]}, {"$push": {"milestones": {**m, "out_of_order": True}}})
        return {"ignored_status": True}
    if st == "settled":
        update["settled_at"] = evt.get("occurred_at")
    if st == "returned":
        await db.ts_recon_queue.insert_one({"item_id": str(uuid.uuid4()), "type": "returned_payment", "payment_id": p["payment_id"],
                                            "reason": evt.get("reason"), "status": "open", "created_at": _iso()})
    await db.ts_payments.update_one({"payment_id": p["payment_id"]}, {"$set": update, "$push": {"milestones": m}})
    return {"applied": st}


@api_router.post("/ts/webhooks/sandbox")
async def sandbox_webhook(request: Request):
    body = await request.body()
    if not hmac.compare_digest(sign(body), request.headers.get("x-sandbox-signature", "")):
        await db.ts_recon_queue.insert_one({"item_id": str(uuid.uuid4()), "type": "failed_event", "reason": "bad signature",
                                            "status": "open", "created_at": _iso()})
        raise HTTPException(401, "Invalid signature")
    return await ingest_event(json.loads(body))


async def _needs_second_approval(org: dict, q: dict) -> bool:
    s = await db.ts_settings.find_one({"id": "global"}, {"_id": 0})
    if not s["dual_approval"] or org["customer_type"] not in CUSTOMER_TYPES:
        return False
    return Decimal(q["amount_minor"]) / (Decimal(10) ** minor(q["funding_currency"])) >= s["dual_approval_threshold_major"]


@api_router.post("/ts/quotes/{quote_id}/accept")
async def accept_quote(quote_id: str, req: AcceptRequest, user: User = Depends(ts_member)):
    org = await my_org(user)
    prior = await db.ts_payments.find_one({"org_id": org["org_id"], "idempotency_key": req.idempotency_key}, {"_id": 0})
    if prior:
        if prior["status"] == "submission_unknown":
            return await reconcile_submission(prior)
        return {**prior, "idempotent_replay": True}
    q = await db.ts_quotes.find_one({"quote_id": quote_id, "org_id": org["org_id"]}, {"_id": 0})
    if not q:
        raise HTTPException(404, "Quote not found")
    if datetime.fromisoformat(q["expires_at"]) < _now():
        raise HTTPException(409, "Quote expired — request a fresh quote and approve again")
    ben = None
    if q["delivery"] == "payout":
        ben = await db.ts_beneficiaries.find_one({"beneficiary_id": req.beneficiary_id, "org_id": org["org_id"]}, {"_id": 0, "account_token": 0})
        if not ben:
            raise HTTPException(400, "Choose a verified beneficiary for a payout")
        if ben["currency"] != q["target_currency"] or ben["country"] != q["destination"]:
            raise HTTPException(400, "Beneficiary currency/country must match the quote")
        if not req.invoice_id or not await db.ts_invoices.find_one({"invoice_id": req.invoice_id, "org_id": org["org_id"]}):
            raise HTTPException(400, "Attach the supplier invoice before paying")
    p = {"payment_id": str(uuid.uuid4()), "org_id": org["org_id"], "idempotency_key": req.idempotency_key, "quote_id": quote_id,
         "kind": "supplier_payment" if q["delivery"] == "payout" else "fx_conversion", "route_id": q["route_id"], "provider": q["provider"],
         "method": q["method"], "amount_minor": q["amount_minor"], "funding_currency": q["funding_currency"],
         "target_currency": q["target_currency"], "target_amount_minor": q["target_amount_minor"], "total_debit_minor": q["total_debit_minor"],
         "fees": q["fees"], "rate": q["rate"], "purpose": q["purpose"], "beneficiary_id": req.beneficiary_id, "invoice_id": req.invoice_id,
         "approvals": [{"user_id": user.user_id, "at": _iso()}], "status": "quote_accepted", "environment": "sandbox", "simulated": True,
         "milestones": [_milestone("quote_accepted", approved_by=user.user_id)], "created_at": _iso()}
    try:
        await db.ts_payments.insert_one(p)
    except DuplicateKeyError:
        return {**(await db.ts_payments.find_one({"org_id": org["org_id"], "idempotency_key": req.idempotency_key}, {"_id": 0})), "idempotent_replay": True}
    await audit(user.user_id, "payment.approve", p["payment_id"])
    if await _needs_second_approval(org, q):
        await db.ts_payments.update_one({"payment_id": p["payment_id"]}, {"$set": {"status": "awaiting_second_approval"}})
        return await db.ts_payments.find_one({"payment_id": p["payment_id"]}, {"_id": 0})
    if q["method"] == "card_funding":
        await db.ts_payments.update_one({"payment_id": p["payment_id"]}, {"$set": {"status": "awaiting_card_funding"},
                                         "$push": {"milestones": _milestone("compliance_review", result="cleared (sandbox screening)")}})
        return await db.ts_payments.find_one({"payment_id": p["payment_id"]}, {"_id": 0})
    return await submit_payment(p, ben)


async def submit_payment(p: dict, ben: Optional[dict]) -> dict:
    await db.ts_payments.update_one({"payment_id": p["payment_id"]}, {"$set": {"status": "funded"}, "$push": {"milestones": {"$each": [
        _milestone("compliance_review", result="cleared (sandbox screening)"),
        _milestone("funded", source="partner balance (simulated debit)")]}}})
    try:
        res = await sandbox_submit(p)
    except TimeoutError:
        await db.ts_payments.update_one({"payment_id": p["payment_id"]}, {"$set": {"status": "submission_unknown"}})
        await db.ts_recon_queue.insert_one({"item_id": str(uuid.uuid4()), "type": "submission_timeout", "payment_id": p["payment_id"],
                                            "status": "open", "created_at": _iso()})
        return await db.ts_payments.find_one({"payment_id": p["payment_id"]}, {"_id": 0})
    await db.ts_payments.update_one({"payment_id": p["payment_id"]}, {"$set": {"status": "submitted", "provider_ref": res["provider_ref"]},
                                     "$push": {"milestones": _milestone("submitted", provider_ref=res["provider_ref"])}})
    asyncio.create_task(simulate(res["provider_ref"], res.get("scenario"), not ben or ben["verification"] == "verified"))
    return await db.ts_payments.find_one({"payment_id": p["payment_id"]}, {"_id": 0})


async def reconcile_submission(p: dict) -> dict:
    entry = await db.ts_sandbox_ledger.find_one({"idempotency_key": p["idempotency_key"]}, {"_id": 0})
    if entry:
        await db.ts_payments.update_one({"payment_id": p["payment_id"]}, {"$set": {"status": "submitted", "provider_ref": entry["provider_ref"]},
            "$push": {"milestones": _milestone("submitted", provider_ref=entry["provider_ref"], reconciled_after_timeout=True)}})
        await db.ts_recon_queue.update_many({"payment_id": p["payment_id"], "type": "submission_timeout"}, {"$set": {"status": "resolved"}})
        asyncio.create_task(simulate(entry["provider_ref"], None, True))
    return {**(await db.ts_payments.find_one({"payment_id": p["payment_id"]}, {"_id": 0})), "reconciled": bool(entry)}


@api_router.post("/ts/payments/{payment_id}/approve")
async def second_approval(payment_id: str, user: User = Depends(ts_member)):
    org = await my_org(user)
    p = await db.ts_payments.find_one({"payment_id": payment_id, "org_id": org["org_id"]}, {"_id": 0})
    if not p or p["status"] != "awaiting_second_approval":
        raise HTTPException(404, "No payment awaiting approval")
    if user.user_id not in org["approver_ids"] or any(a["user_id"] == user.user_id for a in p["approvals"]):
        raise HTTPException(403, "A different approver must give the second approval")
    await db.ts_payments.update_one({"payment_id": payment_id}, {"$push": {"approvals": {"user_id": user.user_id, "at": _iso()}}})
    ben = await db.ts_beneficiaries.find_one({"beneficiary_id": p.get("beneficiary_id")}, {"_id": 0, "account_token": 0}) if p.get("beneficiary_id") else None
    return await submit_payment(p, ben)


@api_router.post("/ts/payments/{payment_id}/reconcile")
async def reconcile_now(payment_id: str, user: User = Depends(ts_member)):
    org = await my_org(user)
    p = await db.ts_payments.find_one({"payment_id": payment_id, "org_id": org["org_id"]}, {"_id": 0})
    if not p or p["status"] != "submission_unknown":
        raise HTTPException(400, "Nothing to reconcile")
    return await reconcile_submission(p)


@api_router.post("/ts/payments/{payment_id}/cancel")
async def cancel_payment(payment_id: str, user: User = Depends(ts_member)):
    org = await my_org(user)
    res = await db.ts_payments.update_one({"payment_id": payment_id, "org_id": org["org_id"],
                                           "status": {"$in": ["awaiting_second_approval", "awaiting_card_funding", "held"]}},
                                          {"$set": {"status": "cancelled"}, "$push": {"milestones": _milestone("cancelled", by=user.user_id)}})
    if not res.modified_count:
        raise HTTPException(400, "This payment can no longer be cancelled")
    return {"ok": True}


@api_router.get("/ts/payments")
async def list_payments(user: User = Depends(ts_member)):
    org = await my_org(user, approved=False)
    return {"payments": await db.ts_payments.find({"org_id": org["org_id"]}, {"_id": 0}).sort("created_at", -1).to_list(200)}


# ---- card funding (Stripe test mode, hosted) ----

@api_router.post("/ts/payments/{payment_id}/card-checkout")
async def card_checkout(payment_id: str, request: Request, user: User = Depends(ts_member)):
    org = await my_org(user)
    p = await db.ts_payments.find_one({"payment_id": payment_id, "org_id": org["org_id"], "status": "awaiting_card_funding"}, {"_id": 0})
    if not p:
        raise HTTPException(404, "No payment awaiting card funding")
    if (stripe.api_key or "").startswith("sk_live"):
        raise HTTPException(503, "Card funding route is not activated for live use")
    base = public_base(request)
    s = await asyncio.to_thread(lambda: stripe.checkout.Session.create(
        mode="payment", payment_method_types=["card"], client_reference_id=payment_id,
        line_items=[{"quantity": 1, "price_data": {"currency": p["funding_currency"].lower(), "unit_amount": p["total_debit_minor"],
                     "product_data": {"name": f"FX purchase {p['funding_currency']}→{p['target_currency']} (sandbox)", "tax_code": "txcd_10000000"}}}],
        payment_method_options={"card": {"request_three_d_secure": "automatic"}},
        success_url=f"{base}/trade-settlement?card_session={{CHECKOUT_SESSION_ID}}", cancel_url=f"{base}/trade-settlement?card=cancelled",
        metadata={"kind": "ts_card_funding", "payment_id": payment_id}))
    await db.ts_payments.update_one({"payment_id": payment_id}, {"$set": {"card_session_id": s.id}})
    return {"checkout_url": s.url}


async def apply_card_session(session_id: str) -> dict:
    s = await asyncio.to_thread(lambda: stripe.checkout.Session.retrieve(session_id, expand=["payment_intent.latest_charge"]))
    p = await db.ts_payments.find_one({"card_session_id": session_id}, {"_id": 0})
    if not p:
        return {"status": "unknown"}
    if s.payment_status != "paid":
        return {"status": p["status"]}
    if p["status"] != "awaiting_card_funding":
        return {"status": p["status"]}
    ch = s.payment_intent.latest_charge
    card = ch.payment_method_details.card if ch and ch.payment_method_details else None
    masked = {"brand": card.brand, "last4": card.last4, "exp": f"{card.exp_month:02d}/{card.exp_year}"} if card else None
    await db.ts_payments.update_one({"payment_id": p["payment_id"], "status": "awaiting_card_funding"}, {"$set": {
        "card": masked, "card_token": s.payment_intent.id}, "$push": {"milestones": _milestone("funded", source="card authorization (Stripe test)",
                                                                                                 provider_ref=s.payment_intent.id)}})
    return await submit_payment(p, None)


@api_router.get("/ts/card-session/{session_id}")
async def card_session_status(session_id: str, user: User = Depends(ts_member)):
    org = await my_org(user)
    if not await db.ts_payments.find_one({"card_session_id": session_id, "org_id": org["org_id"]}):
        raise HTTPException(404, "Not found")
    r = await apply_card_session(session_id)
    return {"status": r.get("status")}


@api_router.post("/ts/test/declined-card")
async def declined_card_demo(user: User = Depends(require_admin)):
    if (stripe.api_key or "").startswith("sk_live"):
        raise HTTPException(503, "Test helpers are disabled with live keys")
    try:
        await asyncio.to_thread(lambda: stripe.PaymentIntent.create(amount=1000, currency="usd", payment_method="pm_card_chargeDeclined",
                                                                     confirm=True, automatic_payment_methods={"enabled": True, "allow_redirects": "never"}))
    except stripe.error.CardError as e:
        return {"declined": True, "code": e.code, "decline_code": getattr(e, "decline_code", None), "message": e.user_message}
    return {"declined": False}


# ---- virtual cards (simulated issuer) ----

@api_router.post("/ts/cards")
async def request_card(req: CardRequest, user: User = Depends(ts_member)):
    org = await my_org(user)
    elig = EligibilityRequest(origin=org["jurisdiction"], destination=org["jurisdiction"], customer_type=org["customer_type"],
                              funding_currency=req.currency, payout_currency=req.currency, purpose=req.purpose,
                              amount_minor=req.spend_limit_minor, funding_method="partner_balance")
    route = await enforce(elig, "sbx-vcard")
    last4 = f"{secrets.randbelow(10000):04d}"
    card = {"card_id": str(uuid.uuid4()), "org_id": org["org_id"], "issuer": route["provider"], "network": "Visa (simulated)",
            "usage": req.usage, "currency": req.currency, "spend_limit_minor": req.spend_limit_minor, "spent_minor": 0,
            "merchant": req.merchant, "purpose": req.purpose, "masked_pan": f"•••• •••• •••• {last4}",
            "expires_at": (_now() + timedelta(days=req.expires_in_days)).date().isoformat(), "status": "active",
            "fees": [{"label": "Issuance fee (simulated)", "amount_minor": 100}], "limitations": "Simulated card; cannot be used at real merchants.",
            "environment": "sandbox", "simulated": True, "transactions": [], "created_at": _iso(), "requested_by": user.user_id}
    await db.ts_cards.insert_one(card)
    await audit(user.user_id, "card.issue", card["card_id"])
    card.pop("_id", None)
    return card


@api_router.get("/ts/cards")
async def list_cards(user: User = Depends(ts_member)):
    org = await my_org(user, approved=False)
    return {"cards": await db.ts_cards.find({"org_id": org["org_id"]}, {"_id": 0}).sort("created_at", -1).to_list(100)}


class CardCharge(BaseModel):
    amount_minor: int = Field(..., gt=0)
    invoice_id: Optional[str] = None


@api_router.post("/ts/cards/{card_id}/simulate-charge")
async def simulate_charge(card_id: str, req: CardCharge, user: User = Depends(ts_member)):
    org = await my_org(user)
    c = await db.ts_cards.find_one({"card_id": card_id, "org_id": org["org_id"]}, {"_id": 0})
    if not c or c["status"] != "active":
        raise HTTPException(400, "Card is not active")
    if c["spent_minor"] + req.amount_minor > c["spend_limit_minor"]:
        raise HTTPException(402, "Declined: exceeds the card's spend limit")
    if req.invoice_id and not await db.ts_invoices.find_one({"invoice_id": req.invoice_id, "org_id": org["org_id"]}):
        raise HTTPException(400, "Invoice not found")
    tx = {"tx_id": "SBX-AUTH-" + secrets.token_hex(4).upper(), "amount_minor": req.amount_minor, "merchant": c["merchant"],
          "invoice_id": req.invoice_id, "reconciled": bool(req.invoice_id), "at": _iso()}
    upd = {"$inc": {"spent_minor": req.amount_minor}, "$push": {"transactions": tx}}
    if c["usage"] == "single_use":
        upd["$set"] = {"status": "used"}
    await db.ts_cards.update_one({"card_id": card_id}, upd)
    return tx


# ---- admin ----

class RouteUpdate(BaseModel):
    status: Literal["Live", "Sandbox", "Partner Onboarding", "Unavailable"]
    activation: dict = Field(default_factory=dict)


@api_router.put("/ts/admin/routes/{route_id}")
async def update_route(route_id: str, req: RouteUpdate, user: User = Depends(require_admin)):
    r = await db.ts_routes.find_one({"route_id": route_id}, {"_id": 0})
    if not r:
        raise HTTPException(404, "Unknown route")
    activation = {k: bool(req.activation.get(k, r["activation"][k])) for k in CHECKLIST}
    if req.status == "Live" and not all(activation.values()):
        raise HTTPException(400, {"message": "Live needs every activation item verified", "missing": [k for k, v in activation.items() if not v]})
    if req.status == "Live" and "SIMULATED" in r["provider"]:
        raise HTTPException(400, "A simulated provider can never be set Live")
    await db.ts_routes.update_one({"route_id": route_id}, {"$set": {"status": req.status, "activation": activation, "updated_by": user.user_id}})
    await audit(user.user_id, "route.update", route_id, status=req.status)
    return {"ok": True}


@api_router.put("/ts/admin/settings")
async def update_settings(dual_approval: bool, threshold_major: int = 10000, user: User = Depends(require_admin)):
    await db.ts_settings.update_one({"id": "global"}, {"$set": {"dual_approval": dual_approval, "dual_approval_threshold_major": threshold_major}})
    return await db.ts_settings.find_one({"id": "global"}, {"_id": 0})


@api_router.get("/ts/admin/overview")
async def admin_overview(user: User = Depends(require_admin)):
    orgs = await db.ts_orgs.find({}, {"_id": 0}).sort("created_at", -1).to_list(200)
    queue = await db.ts_recon_queue.find({"status": "open"}, {"_id": 0}).sort("created_at", -1).to_list(200)
    held = await db.ts_payments.find({"status": {"$in": ["held", "submission_unknown", "returned", "failed"]}}, {"_id": 0}).to_list(200)
    return {"orgs": orgs, "recon_queue": queue, "attention": held, "settings": await db.ts_settings.find_one({"id": "global"}, {"_id": 0}),
            "access_log": await db.ts_access_log.find({}, {"_id": 0}).sort("at", -1).limit(50).to_list(50)}


@api_router.post("/ts/admin/recon/{item_id}/resolve")
async def resolve_recon(item_id: str, user: User = Depends(require_admin)):
    res = await db.ts_recon_queue.update_one({"item_id": item_id, "status": "open"}, {"$set": {"status": "resolved", "resolved_by": user.user_id, "resolved_at": _iso()}})
    if not res.modified_count:
        raise HTTPException(404, "Not found")
    return {"ok": True}


@api_router.get("/ts/admin/coverage-matrix")
async def coverage_matrix(user: User = Depends(require_admin)):
    from global_markets import static_coverage
    countries = await db.gm_countries.find({}, {"_id": 0, "name": 1, "iso2": 1, "region": 1, "currencies": 1, "coverage": 1,
                                                "coverage_checked_at": 1}).sort("name", 1).to_list(400)
    routes = await db.ts_routes.find({}, {"_id": 0}).to_list(100)
    ecb = set((await ecb_rates())["rates"])
    rows = []
    for c in countries:
        rs = [r for r in routes if c["iso2"] in r["destination_countries"] or c["iso2"] in r["origin_countries"]]
        rows.append({"country": c["name"], "iso2": c["iso2"], "region": c["region"], "currency": (c.get("currencies") or [None])[0],
                     "data_sources": ["World Bank WDI", "ECB reference rates" if static_coverage(c, ecb)["fx"] != "Unavailable" else None,
                                      "Finnhub ETF proxy" if static_coverage(c, ecb)["equities"] != "Unavailable" else None, "Google News"],
                     "freshness": c.get("coverage") or static_coverage(c, ecb), "checked_at": c.get("coverage_checked_at"),
                     "corridors": [{"route_id": r["route_id"], "method": r["method"], "partner": r["provider"], "status": r["status"],
                                    "as_origin": c["iso2"] in r["origin_countries"]} for r in rs]})
    for r in rows:
        r["data_sources"] = [s for s in r["data_sources"] if s]
    return {"rows": rows, "routes": routes, "activation_needs": ACTIVATION_NEEDS, "environment": "sandbox"}
