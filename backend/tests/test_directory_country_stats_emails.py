# Directory: country filter, click/view tracking stats, approval/rejection emails, expiry-reminder cron
import os
import time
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
CRON = {"Authorization": f"Bearer {os.environ['WEBHOOK_CRON_SECRET']}"}

mdb = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
CREATED = []
PRIVATE_KEYS = ("stats", "reads", "last_read_at", "owner_email", "user_id", "review_note", "reminded_for", "_id")


def _seed(status="live", days=30, country="Kenya", plan="featured", **kw):
    lid = f"pl_TEST{uuid.uuid4().hex[:8]}"
    now = datetime.now(timezone.utc)
    doc = {"listing_id": lid, "plan": plan, "name": f"TEST_{lid}", "category": "Legal & compliance",
           "tagline": "TEST counsel tagline", "description": "TEST description long enough for validation.",
           "website": "https://example.com", "email": "test_ads@example.com", "phone": "+254700000000", "city": "Nairobi",
           "country": country, "user_id": "test-pay-user", "owner_email": f"test_{lid}@example.com", "review_note": "secret",
           "status": status, "created_at": now.isoformat(), "approved_at": now.isoformat(),
           "live_until": (now + timedelta(days=days)).isoformat(), "stats": {"view": 3}, "reads": 2, "last_read_at": now.isoformat()}
    doc.update(kw)
    mdb.directory_listings.insert_one(doc)
    CREATED.append(lid)
    return lid


@pytest.fixture(scope="module", autouse=True)
def cleanup():
    yield
    mdb.directory_listings.delete_many({"listing_id": {"$in": CREATED}})


def _ids(country):
    r = requests.get(f"{API}/directory", params={"country": country})
    assert r.status_code == 200
    return r.json()


# --- country filter
class TestCountry:
    def test_case_insensitive_and_whitespace(self):
        a = _seed(country="Kenya")
        b = _seed(country="  kenya ")
        c = _seed(country="Kenya Republic")
        d = _seed(country="Kenya", status="pending_review")
        e = _seed(country="Kenya", days=-1)
        f = _seed(country="Nigeria")
        for q in ("Kenya", "KENYA", " kenya "):
            got = {i["listing_id"] for i in _ids(q)["items"]}
            assert a in got and b in got, q
            assert not {c, d, e, f} & got, q

    def test_no_private_fields(self):
        _seed(country="Kenya", plan="premier")
        d = _ids("Kenya")
        for i in d["items"] + d["banners"]:
            for k in PRIVATE_KEYS:
                assert k not in i, k

    def test_regex_injection_safe(self):
        r = requests.get(f"{API}/directory", params={"country": ".*"})
        assert r.status_code == 200 and r.json()["items"] == []

    def test_unknown_country_empty(self):
        assert _ids("Atlantis")["items"] == []


# --- tracking
class TestTrack:
    def test_increments_and_dedupes(self):
        lid = _seed(stats={})
        for ev in ("view", "website", "email", "phone"):
            r = requests.post(f"{API}/directory/track", json={"event": ev, "listing_ids": [lid]})
            assert r.status_code == 200 and r.json() == {"ok": True}
            requests.post(f"{API}/directory/track", json={"event": ev, "listing_ids": [lid]})
        stats = mdb.directory_listings.find_one({"listing_id": lid})["stats"]
        assert stats == {"view": 1, "website": 1, "email": 1, "phone": 1}

    def test_view_multiple_ids(self):
        a, b = _seed(stats={}), _seed(stats={})
        requests.post(f"{API}/directory/track", json={"event": "view", "listing_ids": [a, b, a]})
        assert mdb.directory_listings.find_one({"listing_id": a})["stats"] == {"view": 1}
        assert mdb.directory_listings.find_one({"listing_id": b})["stats"] == {"view": 1}

    def test_click_only_first_id(self):
        a, b = _seed(stats={}), _seed(stats={})
        requests.post(f"{API}/directory/track", json={"event": "website", "listing_ids": [a, b]})
        assert mdb.directory_listings.find_one({"listing_id": a})["stats"] == {"website": 1}
        assert mdb.directory_listings.find_one({"listing_id": b})["stats"] == {}

    def test_not_live_not_incremented(self):
        lid = _seed(status="pending_review", stats={})
        requests.post(f"{API}/directory/track", json={"event": "view", "listing_ids": [lid]})
        assert mdb.directory_listings.find_one({"listing_id": lid})["stats"] == {}

    def test_validation(self):
        assert requests.post(f"{API}/directory/track", json={"event": "hack", "listing_ids": ["x"]}).status_code == 422
        assert requests.post(f"{API}/directory/track", json={"event": "view", "listing_ids": []}).status_code == 422
        assert requests.post(f"{API}/directory/track", json={"event": "view", "listing_ids": ["x"] * 61}).status_code == 422

    def test_mine_returns_stats(self):
        lid = _seed(stats={"view": 7, "website": 2, "email": 1, "phone": 4})
        r = requests.get(f"{API}/directory/mine", headers=PAY)
        assert r.status_code == 200
        it = next(i for i in r.json()["items"] if i["listing_id"] == lid)
        assert it["stats"] == {"view": 7, "website": 2, "email": 1, "phone": 4}
        assert "user_id" not in it


# --- admin review emails
class TestReviewEmails:
    def test_approve_still_works(self):
        lid = _seed(status="pending_review", live_until=None)
        r = requests.post(f"{API}/directory/admin/{lid}", headers=ADMIN, json={"decision": "approve"}, timeout=60)
        assert r.status_code == 200 and r.json()["status"] == "live"
        doc = mdb.directory_listings.find_one({"listing_id": lid})
        assert doc["status"] == "live" and doc["live_until"]

    def test_reject_still_works(self):
        lid = _seed(status="pending_review")
        r = requests.post(f"{API}/directory/admin/{lid}", headers=ADMIN, json={"decision": "reject", "note": "<b>x</b>"}, timeout=60)
        assert r.status_code == 200 and r.json() == {"ok": True, "status": "rejected", "refunded": False}

    def test_missing_owner_email_does_not_break(self):
        lid = _seed(status="pending_review")
        mdb.directory_listings.update_one({"listing_id": lid}, {"$unset": {"owner_email": ""}})
        r = requests.post(f"{API}/directory/admin/{lid}", headers=ADMIN, json={"decision": "approve"}, timeout=60)
        assert r.status_code == 200

    def test_review_requires_admin(self):
        lid = _seed(status="pending_review")
        assert requests.post(f"{API}/directory/admin/{lid}", headers=PAY, json={"decision": "approve"}).status_code == 403


# --- expiry reminder cron
class TestCron:
    def test_requires_secret(self):
        assert requests.post(f"{API}/cron/directory-reminders").status_code == 401
        assert requests.post(f"{API}/cron/directory-reminders", headers={"Authorization": "Bearer wrong"}).status_code == 401

    def test_accepts_with_secret(self):
        soon = _seed(days=2)
        later = _seed(days=10)
        r = requests.post(f"{API}/cron/directory-reminders", headers=CRON)
        assert r.status_code == 200 and r.json() == {"accepted": True}
        time.sleep(8)
        # example.com is undeliverable -> reminded_for must NOT be set on failed send; never set for far-off ads
        assert "reminded_for" not in mdb.directory_listings.find_one({"listing_id": later})
        print("soon reminded_for:", mdb.directory_listings.find_one({"listing_id": soon}).get("reminded_for"))
