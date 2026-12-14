# Iteration 15: New membership prices, Capital Seeker plans for companies, Road Show service
import os
import uuid
from datetime import datetime, timezone, timedelta

import pytest
import requests
import stripe
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv("/app/backend/.env")
stripe.api_key = os.environ.get("STRIPE_SECRET_KEY")
BASE_URL = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/")
mdb = MongoClient(os.environ.get("MONGO_URL"))[os.environ.get("DB_NAME")]
RUN = uuid.uuid4().hex[:6]
USERS = {k: f"t1s-{k}-{RUN}" for k in ("co", "co2", "inv", "free")}
TOK = {k: f"TEST_tok_s_{k}_{RUN}" for k in USERS}
ORIGIN = BASE_URL
FUTURE = (datetime.now(timezone.utc) + timedelta(days=30)).date().isoformat()
PAST = (datetime.now(timezone.utc) - timedelta(days=2)).date().isoformat()

CO = dict(role="company", name=f"TEST_SeekerCo {RUN}", headline="Payments infra for SMBs", about="We run payment rails for small businesses in the US.",
          sectors=["Fintech"], stage="Growth", amount_min=3_000_000, amount_max=3_000_000, region="Northeast", seeking=["investors"])
INV = dict(role="investor", name=f"TEST_SeekerInv {RUN}", headline="Growth capital for fintech", about="We write growth checks into fintech software.",
           sectors=["Fintech"], stages=["Growth"], amount_min=1_000_000, amount_max=20_000_000, region="Northeast")


def api(method, path, token=None, **kw):
    return requests.request(method, f"{BASE_URL}/api{path}", headers={"Authorization": f"Bearer {token}"} if token else {}, timeout=120, **kw)


@pytest.fixture(scope="module", autouse=True)
def seed():
    now = datetime.now(timezone.utc)
    for k, uid in USERS.items():
        mdb.users.insert_one({"user_id": uid, "email": f"{uid}@example.com", "name": f"TEST {k}", "role": "user", "created_at": now.isoformat()})
        mdb.user_sessions.insert_one({"session_token": TOK[k], "user_id": uid, "session_id": f"TEST_{uid}",
                                      "created_at": now.isoformat(), "expires_at": (now + timedelta(days=1)).isoformat()})
    mdb.payment_transactions.insert_one({"session_id": f"TEST_cs_{USERS['inv']}", "user_id": USERS["inv"], "lookup_key": "insider_monthly",
                                         "tier": "insider", "amount": 50, "payment_status": "paid", "status": "completed",
                                         "updated_at": now.isoformat(), "created_at": now.isoformat()})
    yield
    ids = list(USERS.values())
    pids = [p["profile_id"] for p in mdb.match_profiles.find({"user_id": {"$in": ids}}, {"profile_id": 1})]
    if pids:
        mdb.match_likes.delete_many({"$or": [{"from_profile": {"$in": pids}}, {"to_profile": {"$in": pids}}]})
        mdb.match_scores.delete_many({"key": {"$regex": "|".join(pids)}})
    for coll in ("match_profiles", "seeker_subscriptions", "seeker_checkouts", "roadshow_bookings", "payment_transactions", "users"):
        mdb[coll].delete_many({"user_id": {"$in": ids}})
    mdb.user_sessions.delete_many({"session_token": {"$in": list(TOK.values())}})
    for s in mdb.seeker_checkouts.find({"user_id": {"$in": ids}}):
        pass


# ---- Membership prices ----
class TestMembership:
    def test_plan_amounts(self):
        d = {p["lookup_key"]: p["amount"] for p in api("GET", "/payments/plans").json()}
        assert d == {"insider_monthly": 50, "insider_yearly": 500, "inner_circle_monthly": 120, "inner_circle_yearly": 1200}

    def test_insider_checkout_is_50(self):
        r = api("POST", "/payments/checkout", TOK["free"], json={"lookup_key": "insider_monthly", "origin_url": ORIGIN})
        assert r.status_code == 200, r.text
        sid = r.json()["session_id"]
        assert "checkout.stripe.com" in r.json()["checkout_url"]
        items = stripe.checkout.Session.list_line_items(sid)
        assert items.data[0].price.unit_amount == 5000
        assert items.data[0].price.recurring.interval == "month"
        stripe.checkout.Session.expire(sid)

    @pytest.mark.parametrize("key,cents,interval", [("insider_yearly", 50000, "year"), ("inner_circle_monthly", 12000, "month"),
                                                    ("inner_circle_yearly", 120000, "year")])
    def test_stripe_prices(self, key, cents, interval):
        p = stripe.Price.list(lookup_keys=[key], active=True, limit=1).data[0]
        assert p.unit_amount == cents and p.recurring.interval == interval


# ---- Capital Seeker plans & company profile ----
class TestSeeker:
    def test_seeker_plans(self):
        d = api("GET", "/seeker/plans").json()
        assert d["tiers"]["seeker_1"]["min"] == 1_000_000 and d["tiers"]["seeker_1"]["max"] == 5_000_000
        assert d["tiers"]["seeker_2"]["min"] == 5_000_001 and d["tiers"]["seeker_2"]["max"] == 50_000_000
        assert {p["lookup_key"]: p["amount"] for p in d["plans"]} == {"seeker_1_monthly": 2500, "seeker_1_yearly": 25000,
                                                                     "seeker_2_monthly": 4500, "seeker_2_yearly": 45000}

    def test_profile_validation(self):
        assert api("PUT", "/match/profile", TOK["co"], json=CO).status_code == 400
        assert api("PUT", "/match/profile", TOK["co"], json={**CO, "project_tier": "seeker_1", "amount_min": 6_000_000, "amount_max": 6_000_000}).status_code == 400
        assert api("PUT", "/match/profile", TOK["co"], json={**CO, "project_tier": "seeker_2", "amount_max": 3_000_000}).status_code == 400
        r = api("PUT", "/match/profile", TOK["co"], json={**CO, "project_tier": "seeker_1"})
        assert r.status_code == 200, r.text
        assert r.json()["project_tier"] == "seeker_1" and r.json()["amount_max"] == 3_000_000
        r2 = api("PUT", "/match/profile", TOK["co2"], json={**CO, "name": f"TEST_SeekerCo2 {RUN}", "project_tier": "seeker_2",
                                                              "amount_min": 10_000_000, "amount_max": 10_000_000})
        assert r2.status_code == 200, r2.text

    def test_non_member_cannot_save_investor(self):
        assert api("PUT", "/match/profile", TOK["free"], json=INV).status_code == 403
        assert api("PUT", "/match/profile", TOK["free"], json={**INV, "role": "customer"}).status_code == 403
        assert api("PUT", "/match/profile", TOK["inv"], json=INV).status_code == 200

    def test_company_without_seeker_blocked(self):
        d = api("GET", "/match/me", TOK["co"]).json()
        assert d["has_access"] is False and d["access_reason"] == "seeker_required"
        for path in ("/match/suggestions", "/match/matches", "/match/slots"):
            assert api("GET", path, TOK["co"]).status_code == 403, path

    def test_paying_member_company_blocked(self):
        d = api("GET", "/match/me", "test_pay_token").json()
        assert d["has_membership"] is True
        assert d["has_access"] is False and d["access_reason"] == "seeker_required"
        assert api("GET", "/match/suggestions", "test_pay_token").status_code == 403

    def test_checkout_tier_match(self):
        assert api("POST", "/seeker/checkout", TOK["co"], json={"lookup_key": "seeker_2_monthly", "origin_url": ORIGIN}).status_code == 400
        assert api("POST", "/seeker/checkout", TOK["inv"], json={"lookup_key": "seeker_1_monthly", "origin_url": ORIGIN}).status_code == 400
        assert api("POST", "/seeker/checkout", TOK["co"], json={"lookup_key": "bogus", "origin_url": ORIGIN}).status_code == 422
        r = api("POST", "/seeker/checkout", TOK["co"], json={"lookup_key": "seeker_1_monthly", "origin_url": ORIGIN})
        assert r.status_code == 200, r.text
        assert "checkout.stripe.com" in r.json()["checkout_url"]
        rec = mdb.seeker_checkouts.find_one({"user_id": USERS["co"], "status": "open"})
        items = stripe.checkout.Session.list_line_items(rec["session_id"])
        assert items.data[0].price.unit_amount == 250000
        # second checkout expires the first
        r2 = api("POST", "/seeker/checkout", TOK["co"], json={"lookup_key": "seeker_1_yearly", "origin_url": ORIGIN})
        assert r2.status_code == 200
        assert mdb.seeker_checkouts.find_one({"session_id": rec["session_id"]})["status"] == "expired"

    def test_status_not_complete(self):
        rec = mdb.seeker_checkouts.find_one({"user_id": USERS["co"], "status": "open"})
        r = api("GET", f"/seeker/status/{rec['session_id']}", TOK["co"])
        assert r.status_code == 200 and r.json()["active"] is False
        assert api("GET", f"/seeker/status/{rec['session_id']}", TOK["co2"]).status_code == 404

    def test_active_seeker_unlocks(self):
        # Simulated active sub (fake Stripe id -> sync fails, local status kept)
        mdb.seeker_subscriptions.insert_one({"stripe_subscription_id": f"sub_TEST_{RUN}", "user_id": USERS["co"], "lookup_key": "seeker_1_monthly",
                                             "tier": "seeker_1", "status": "active", "updated_at": datetime.now(timezone.utc).isoformat()})
        d = api("GET", "/match/me", TOK["co"]).json()
        assert d["has_access"] is True, d
        me = api("GET", "/seeker/me", TOK["co"]).json()
        assert me["subscription"]["plan_name"] == "Capital Seeker · $1M–$5M"
        assert api("GET", "/match/matches", TOK["co"]).status_code == 200

    def test_seeker_upgrade_on_tier_change(self):
        r = api("PUT", "/match/profile", TOK["co"], json={**CO, "project_tier": "seeker_2", "amount_min": 8_000_000, "amount_max": 8_000_000})
        assert r.status_code == 200
        d = api("GET", "/match/me", TOK["co"]).json()
        assert d["has_access"] is False and d["access_reason"] == "seeker_upgrade"
        api("PUT", "/match/profile", TOK["co"], json={**CO, "project_tier": "seeker_1"})
        assert api("GET", "/match/me", TOK["co"]).json()["has_access"] is True

    def test_investor_suggestions_only_paid_companies(self):
        r = api("GET", "/match/suggestions", TOK["inv"])
        assert r.status_code == 200, r.text
        sugg = r.json()["suggestions"]
        paid = {s["user_id"] for s in mdb.seeker_subscriptions.find({"status": {"$in": ["active", "trialing"]}})}
        paid_pids = {p["profile_id"] for p in mdb.match_profiles.find({"user_id": {"$in": list(paid)}, "role": "company"})}
        companies = [s for s in sugg if s["role"] == "company"]
        assert all(s["profile_id"] in paid_pids for s in companies), companies
        names = [s["name"] for s in sugg]
        assert f"TEST_SeekerCo2 {RUN}" not in names
        assert "Ledgerline" not in names
        assert f"TEST_SeekerCo {RUN}" in names


# ---- Road Show ----
class TestRoadShow:
    def test_public_default(self):
        d = api("GET", "/roadshow").json()
        assert d["price_usd"] is None and "Investor meetings" in d["description"]

    def test_checkout_no_plan_403(self):
        body = {"cities": "New York, London", "preferred_start": FUTURE, "notes": "", "origin_url": ORIGIN}
        assert api("POST", "/roadshow/checkout", TOK["co2"], json=body).status_code == 403
        assert api("POST", "/roadshow/checkout", TOK["inv"], json=body).status_code == 403
        assert api("POST", "/roadshow/checkout", json=body).status_code == 401

    def test_checkout_no_price_503(self):
        body = {"cities": "New York, London", "preferred_start": FUTURE, "notes": "", "origin_url": ORIGIN}
        assert api("POST", "/roadshow/checkout", TOK["co"], json=body).status_code == 503

    def test_admin_settings_and_checkout(self):
        desc = api("GET", "/roadshow").json()["description"]
        assert api("PUT", "/roadshow/admin/settings", "test_pay_token", json={"price_usd": 5000, "description": desc}).status_code == 403
        try:
            r = api("PUT", "/roadshow/admin/settings", "test_admin_token", json={"price_usd": 7500, "description": desc})
            assert r.status_code == 200 and r.json()["price_usd"] == 7500
            assert api("GET", "/roadshow").json()["price_usd"] == 7500
            past = {"cities": "New York", "preferred_start": PAST, "notes": "", "origin_url": ORIGIN}
            assert api("POST", "/roadshow/checkout", TOK["co"], json=past).status_code == 400
            body = {"cities": "TEST New York, London", "preferred_start": FUTURE, "notes": "TEST", "origin_url": ORIGIN}
            r = api("POST", "/roadshow/checkout", TOK["co"], json=body)
            assert r.status_code == 200, r.text
            assert "checkout.stripe.com" in r.json()["checkout_url"]
            b = mdb.roadshow_bookings.find_one({"user_id": USERS["co"]})
            assert b["amount"] == 7500 and b["status"] == "pending_payment"
            assert stripe.checkout.Session.list_line_items(b["session_id"]).data[0].amount_total == 750000
            # pending bookings hidden
            assert api("GET", "/roadshow/mine", TOK["co"]).json()["bookings"] == []
            assert api("POST", f"/roadshow/admin/bookings/{b['booking_id']}", "test_admin_token", json={"status": "scheduled"}).status_code == 404
            stripe.checkout.Session.expire(b["session_id"])
            # simulate paid then admin status updates
            mdb.roadshow_bookings.update_one({"booking_id": b["booking_id"]}, {"$set": {"status": "paid"}})
            lst = api("GET", "/roadshow/admin/bookings", "test_admin_token").json()["bookings"]
            assert any(x["booking_id"] == b["booking_id"] for x in lst)
            assert api("GET", "/roadshow/admin/bookings", "test_pay_token").status_code == 403
            for st in ("scheduled", "completed", "canceled"):
                rr = api("POST", f"/roadshow/admin/bookings/{b['booking_id']}", "test_admin_token", json={"status": st, "schedule_note": "TEST note"})
                assert rr.status_code == 200
                assert mdb.roadshow_bookings.find_one({"booking_id": b["booking_id"]})["status"] == st
            mine = api("GET", "/roadshow/mine", TOK["co"]).json()["bookings"]
            assert mine[0]["status"] == "canceled" and "session_id" not in mine[0]
        finally:
            r = api("PUT", "/roadshow/admin/settings", "test_admin_token", json={"price_usd": None, "description": desc})
            assert r.status_code == 200 and r.json()["price_usd"] is None

    def test_settings_validation(self):
        assert api("PUT", "/roadshow/admin/settings", "test_admin_token", json={"price_usd": 0, "description": "x" * 20}).status_code == 422
        assert api("PUT", "/roadshow/admin/settings", "test_admin_token", json={"price_usd": None, "description": "short"}).status_code == 422
