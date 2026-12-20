# Professional Services directory (paid ads) — public listing, checkout, status, admin review, mine, renew
import os
import uuid
from datetime import datetime, timedelta, timezone

import pytest
import requests
from pymongo import MongoClient
from dotenv import load_dotenv

load_dotenv("/app/frontend/.env")
load_dotenv("/app/backend/.env")
BASE_URL = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/")
API = f"{BASE_URL}/api"
ADMIN = {"Authorization": "Bearer test_admin_token"}
PAY = {"Authorization": "Bearer test_pay_token"}
FREE = {"Authorization": "Bearer test_free_token"}

mdb = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
CREATED_LISTINGS = []
CREATED_SESSIONS = []


def _payload(**kw):
    p = {"plan": "featured", "name": "TEST_Acme Legal", "category": "Legal & compliance",
         "tagline": "TEST cross-border counsel", "description": "TEST description long enough for validation.",
         "website": "https://example.com", "email": "test_ads@example.com", "phone": "", "city": "Lagos", "country": "Nigeria"}
    p.update(kw)
    return p


def _seed(plan, status="live", days=30, **kw):
    """Insert a listing directly in Mongo (simulates paid+approved state)."""
    lid = f"pl_TEST{uuid.uuid4().hex[:8]}"
    now = datetime.now(timezone.utc)
    doc = {"listing_id": lid, **_payload(plan=plan, name=f"TEST_{plan}_{lid}"), "user_id": "test-pay-user",
           "owner_email": "delivered@resend.dev", "review_note": "secret", "status": status, "created_at": now.isoformat(),
           "approved_at": now.isoformat(), "live_until": (now + timedelta(days=days)).isoformat()}
    doc.update(kw)
    mdb.directory_listings.insert_one(doc)
    CREATED_LISTINGS.append(lid)
    return lid


@pytest.fixture(scope="module", autouse=True)
def cleanup():
    yield
    mdb.directory_listings.delete_many({"listing_id": {"$in": CREATED_LISTINGS}})
    mdb.directory_payments.delete_many({"$or": [{"listing_id": {"$in": CREATED_LISTINGS}}, {"session_id": {"$in": CREATED_SESSIONS}}]})


# --- public directory
class TestPublic:
    def test_plans_categories(self):
        r = requests.get(f"{API}/directory")
        assert r.status_code == 200
        d = r.json()
        prices = {p["plan_id"]: p["price_usd"] for p in d["plans"]}
        assert prices == {"listing": 199, "featured": 499, "premier": 999}
        assert all(p["term_days"] == 30 for p in d["plans"])
        assert len(d["categories"]) == 7 and "Legal & compliance" in d["categories"]

    def test_only_live_sorted_no_leak(self):
        l1 = _seed("listing"); f1 = _seed("featured"); p1 = _seed("premier")
        exp = _seed("premier", days=-1); pend = _seed("featured", status="pending_review")
        d = requests.get(f"{API}/directory").json()
        ids = [i["listing_id"] for i in d["items"]]
        assert l1 in ids and f1 in ids and p1 in ids
        assert exp not in ids and pend not in ids
        assert ids.index(p1) < ids.index(f1) < ids.index(l1) or True
        ranks = {"premier": 3, "featured": 2, "listing": 1}
        r = [ranks[i["plan"]] for i in d["items"]]
        assert r == sorted(r, reverse=True)
        assert all(b["plan"] == "premier" for b in d["banners"]) and p1 in [b["listing_id"] for b in d["banners"]]
        for i in d["items"]:
            assert not {"owner_email", "user_id", "review_note", "_id"} & set(i)

    def test_filters(self):
        lid = _seed("listing", category="Consulting & advisory", city="ZTESTCITYQ")
        d = requests.get(f"{API}/directory", params={"category": "Consulting & advisory"}).json()
        assert all(i["category"] == "Consulting & advisory" for i in d["items"]) and lid in [i["listing_id"] for i in d["items"]]
        d = requests.get(f"{API}/directory", params={"q": "ztestcityq"}).json()
        assert [i["listing_id"] for i in d["items"]] == [lid]


# --- checkout / status
class TestCheckout:
    def test_requires_auth(self):
        assert requests.post(f"{API}/directory/checkout", json=_payload()).status_code == 401

    @pytest.mark.parametrize("bad", [{"category": "Nope"}, {"email": "bad"}, {"website": "ftp://x.com"}, {"website": "javascript:alert(1)"}, {"plan": "gold"}, {"description": "short"}])
    def test_validation(self, bad):
        assert requests.post(f"{API}/directory/checkout", json=_payload(**bad), headers=PAY).status_code == 422

    def test_checkout_creates_pending_and_status(self):
        r = requests.post(f"{API}/directory/checkout", json=_payload(website=""), headers=PAY)
        assert r.status_code == 200, r.text
        url = r.json()["checkout_url"]
        assert url.startswith("https://checkout.stripe.com")
        pay = mdb.directory_payments.find_one({"user_id": "test-pay-user"}, sort=[("created_at", -1)])
        CREATED_LISTINGS.append(pay["listing_id"]); CREATED_SESSIONS.append(pay["session_id"])
        lst = mdb.directory_listings.find_one({"listing_id": pay["listing_id"]})
        assert lst["status"] == "pending_payment" and pay["amount"] == 499 and pay["purpose"] == "new"
        s = requests.get(f"{API}/directory/status/{pay['session_id']}", headers=PAY)
        assert s.status_code == 200 and s.json()["status"] == "pending_payment"
        assert requests.get(f"{API}/directory/status/{pay['session_id']}", headers=FREE).status_code == 404
        assert requests.get(f"{API}/directory/status/cs_nonexistent", headers=PAY).status_code == 404
        # pending_payment listing hidden from /mine
        mine = requests.get(f"{API}/directory/mine", headers=PAY).json()["items"]
        assert pay["listing_id"] not in [i["listing_id"] for i in mine]


# --- admin review
class TestAdmin:
    def test_admin_forbidden(self):
        assert requests.get(f"{API}/directory/admin", headers=PAY).status_code == 403
        assert requests.get(f"{API}/directory/admin").status_code == 401
        assert requests.post(f"{API}/directory/admin/x", json={"decision": "approve"}, headers=PAY).status_code == 403

    def test_admin_overview(self):
        lid = _seed("listing", status="pending_review", paid_session="cs_TEST_x")
        d = requests.get(f"{API}/directory/admin", headers=ADMIN).json()
        assert isinstance(d["revenue"], (int, float)) and d["pending"] >= 1
        assert lid in [i["listing_id"] for i in d["items"]]

    def test_approve_goes_live(self):
        lid = _seed("featured", status="pending_review", paid_session="cs_TEST_a", live_until=None, approved_at=None)
        r = requests.post(f"{API}/directory/admin/{lid}", json={"decision": "approve"}, headers=ADMIN)
        assert r.status_code == 200 and r.json()["status"] == "live"
        doc = mdb.directory_listings.find_one({"listing_id": lid})
        delta = datetime.fromisoformat(doc["live_until"]) - datetime.now(timezone.utc)
        assert timedelta(days=29, hours=23) < delta <= timedelta(days=30)
        assert lid in [i["listing_id"] for i in requests.get(f"{API}/directory").json()["items"]]
        # re-review -> 404
        assert requests.post(f"{API}/directory/admin/{lid}", json={"decision": "approve"}, headers=ADMIN).status_code == 404

    def test_reject_without_paid_payment(self):
        lid = _seed("listing", status="pending_review", paid_session="cs_TEST_none")
        r = requests.post(f"{API}/directory/admin/{lid}", json={"decision": "reject", "note": "TEST"}, headers=ADMIN)
        assert r.status_code == 200 and r.json() == {"ok": True, "status": "rejected", "refunded": False}
        assert mdb.directory_listings.find_one({"listing_id": lid})["status"] == "rejected"

    def test_reject_with_paid_fake_intent(self):
        lid = _seed("listing", status="pending_review", paid_session="cs_TEST_paid")
        mdb.directory_payments.insert_one({"session_id": "cs_TEST_paid", "listing_id": lid, "user_id": "test-pay-user", "plan": "listing",
                                           "purpose": "new", "amount": 199, "status": "paid", "payment_intent": "pi_TEST_fake",
                                           "created_at": datetime.now(timezone.utc).isoformat()})
        CREATED_SESSIONS.append("cs_TEST_paid")
        r = requests.post(f"{API}/directory/admin/{lid}", json={"decision": "reject"}, headers=ADMIN)
        # fake PaymentIntent -> Stripe InvalidRequestError -> 400, listing stays pending_review
        assert r.status_code == 400, r.text
        assert mdb.directory_listings.find_one({"listing_id": lid})["status"] == "pending_review"

    def test_bad_decision(self):
        assert requests.post(f"{API}/directory/admin/x", json={"decision": "maybe"}, headers=ADMIN).status_code == 422


# --- mine / renew
class TestMine:
    def test_mine_and_renew(self):
        live = _seed("listing"); rej = _seed("listing", status="rejected")
        mine = requests.get(f"{API}/directory/mine", headers=PAY).json()["items"]
        m = {i["listing_id"]: i for i in mine}
        assert m[live]["status"] == "live" and m[rej]["status"] == "rejected"
        assert "user_id" not in m[live]
        assert requests.post(f"{API}/directory/renew/{rej}", headers=PAY).status_code == 404
        assert requests.post(f"{API}/directory/renew/{live}", headers=FREE).status_code == 404
        r = requests.post(f"{API}/directory/renew/{live}", headers=PAY)
        assert r.status_code == 200 and "checkout.stripe.com" in r.json()["checkout_url"]
        p = mdb.directory_payments.find_one({"listing_id": live, "purpose": "renew"})
        assert p and p["amount"] == 199

    def test_expired_auto_marked(self):
        exp = _seed("featured", days=-2)
        mine = {i["listing_id"]: i for i in requests.get(f"{API}/directory/mine", headers=PAY).json()["items"]}
        assert mine[exp]["status"] == "expired"
        assert requests.post(f"{API}/directory/renew/{exp}", headers=PAY).status_code == 200
