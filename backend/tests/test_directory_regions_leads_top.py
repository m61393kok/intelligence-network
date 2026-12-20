# Directory: region packs, serves max 30, "Request a quote" leads (public enquiry), Most-contacted badge, monthly report Quote requests row
import asyncio
import os
import re
import sys
import uuid
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

import pytest
import requests
from pymongo import MongoClient
from dotenv import load_dotenv

load_dotenv("/app/frontend/.env")
load_dotenv("/app/backend/.env")
BASE_URL = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/")
API = f"{BASE_URL}/api"
PAY = {"Authorization": "Bearer test_pay_token"}

mdb = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
CREATED = []
START = datetime.now(timezone.utc) - timedelta(seconds=5)
NOW = datetime.now(timezone.utc)
LAST = (NOW.replace(day=1) - timedelta(days=1)).strftime("%Y-%m")
CUR = NOW.strftime("%Y-%m")


def _seed(status="live", days=30, country="Kenya", plan="featured", user_id="test-pay-user", **kw):
    lid = f"pl_TEST{uuid.uuid4().hex[:8]}"
    doc = {"listing_id": lid, "plan": plan, "name": f"TEST_{lid}", "category": "Legal & compliance",
           "tagline": "TEST counsel tagline", "description": "TEST description long enough for validation.",
           "website": "https://example.com", "email": "test_ads@example.com", "phone": "", "city": "Nairobi",
           "country": country, "serves": [], "user_id": user_id, "owner_email": f"test_{lid}@example.com",
           "status": status, "created_at": NOW.isoformat(), "approved_at": (NOW - timedelta(days=40)).isoformat(),
           "live_until": (NOW + timedelta(days=days)).isoformat(), "stats": {"view": 1}}
    doc.update(kw)
    mdb.directory_listings.insert_one(doc)
    CREATED.append(lid)
    return lid


def _clear_throttle():
    # throttle docs are keyed by ingress IP (shared by all test traffic); clear only this kind
    mdb.lead_throttle.delete_many({"kind": "dir_lead"})


@pytest.fixture(scope="module", autouse=True)
def cleanup():
    yield
    mdb.directory_listings.delete_many({"listing_id": {"$in": CREATED}})
    mdb.directory_payments.delete_many({"listing_id": {"$in": CREATED}})
    mdb.directory_leads.delete_many({"listing_id": {"$in": CREATED}})
    _clear_throttle()


LEAD = {"name": "TEST_Buyer", "email": "test_buyer@example.com", "company": "TEST Co", "phone": "+1 555",
        "message": "We need a quote for a subsidiary set-up in Kenya please."}


# --- region packs
class TestRegions:
    def test_curated_and_subregions(self):
        r = requests.get(f"{API}/directory/regions", timeout=30)
        assert r.status_code == 200
        regs = {x["name"]: x["countries"] for x in r.json()["regions"]}
        expect = {"East Africa": 9, "West Africa": 15, "Southern Africa": 12, "Central Africa": 7, "The Gulf (GCC)": 6}
        for k, n in expect.items():
            assert len(regs[k]) == n, (k, regs.get(k))
        assert "Sub-Saharan Africa" not in regs
        assert "Northern Africa" in regs
        roster = {d["name"] for d in mdb.gm_countries.find({}, {"name": 1})}
        for k, v in regs.items():
            assert set(v) <= roster, k
            assert v == sorted(v)
        assert "United Republic of Tanzania" in regs["East Africa"]
        assert "Côte d’Ivoire" in regs["West Africa"]


# --- max serves 30
class TestMaxServes:
    def test_checkout_30_ok_31_rejected(self):
        names = [d["name"] for d in mdb.gm_countries.find({"name": {"$ne": "Kenya"}}, {"name": 1}).limit(31)]
        body = {"plan": "listing", "name": "TEST_Firm 30", "category": "Legal & compliance", "tagline": "TEST tagline here",
                "description": "TEST description that is long enough for validation.", "email": "test_firm@example.com", "country": "Kenya"}
        r = requests.post(f"{API}/directory/checkout", headers=PAY, json={**body, "serves": names[:31]}, timeout=60)
        assert r.status_code == 422
        r = requests.post(f"{API}/directory/checkout", headers=PAY, json={**body, "serves": names[:30]}, timeout=60)
        assert r.status_code == 200, r.text
        sid = re.search(r"(cs_test_[A-Za-z0-9]+)", r.json()["checkout_url"]).group(1)
        pay = mdb.directory_payments.find_one({"session_id": sid})
        CREATED.append(pay["listing_id"])
        assert len(mdb.directory_listings.find_one({"listing_id": pay["listing_id"]})["serves"]) == 30

    def test_put_countries_30_ok_31_rejected(self):
        lid = _seed()
        names = [d["name"] for d in mdb.gm_countries.find({"name": {"$ne": "Kenya"}}, {"name": 1}).limit(31)]
        r = requests.put(f"{API}/directory/mine/{lid}/countries", headers=PAY, json={"serves": names}, timeout=30)
        assert r.status_code == 422
        r = requests.put(f"{API}/directory/mine/{lid}/countries", headers=PAY, json={"serves": names[:30]}, timeout=30)
        assert r.status_code == 200 and len(r.json()["serves"]) == 30
        assert len(mdb.directory_listings.find_one({"listing_id": lid})["serves"]) == 30

    def test_max_serves_exposed(self):
        assert requests.get(f"{API}/directory", timeout=30).json()["max_serves"] == 30
        assert requests.get(f"{API}/directory/mine", headers=PAY, timeout=30).json()["max_serves"] == 30


# --- leads (Request a quote)
class TestLeads:
    def test_success_persists_and_counts(self):
        _clear_throttle()
        lid = _seed()
        r = requests.post(f"{API}/directory/{lid}/enquiry", json=LEAD, timeout=60)
        assert r.status_code == 200 and r.json() == {"ok": True}
        lead = mdb.directory_leads.find_one({"listing_id": lid})
        assert lead["name"] == "TEST_Buyer" and lead["email"] == LEAD["email"] and lead["company"] == "TEST Co"
        assert "website" not in lead and lead["lead_id"].startswith("dl_")
        rec = mdb.directory_listings.find_one({"listing_id": lid})
        assert rec["stats"]["lead"] == 1 and rec["monthly"][CUR]["lead"] == 1
        mine = requests.get(f"{API}/directory/mine", headers=PAY, timeout=30).json()["items"]
        m = next(i for i in mine if i["listing_id"] == lid)
        assert len(m["leads"]) == 1 and m["leads"][0]["message"] == LEAD["message"] and "_id" not in m["leads"][0]

    def test_validation(self):
        _clear_throttle()
        lid = _seed()
        for bad in ({**LEAD, "name": "A"}, {**LEAD, "email": "nope"}, {**LEAD, "message": "too short"}, {**LEAD, "website": "http://spam"}):
            r = requests.post(f"{API}/directory/{lid}/enquiry", json=bad, timeout=30)
            assert r.status_code == 422, bad
        assert mdb.directory_leads.count_documents({"listing_id": lid}) == 0

    def test_non_live_404(self):
        _clear_throttle()
        for lid in (_seed(status="expired"), _seed(status="pending_review"), _seed(days=-1), "pl_doesnotexist"):
            r = requests.post(f"{API}/directory/{lid}/enquiry", json=LEAD, timeout=30)
            assert r.status_code == 404, lid

    def test_throttle_429(self):
        _clear_throttle()
        lid = _seed()
        codes = [requests.post(f"{API}/directory/{lid}/enquiry", json=LEAD, timeout=60).status_code for _ in range(6)]
        assert codes[:5] == [200] * 5 and codes[5] == 429, codes
        assert mdb.directory_leads.count_documents({"listing_id": lid}) == 5
        _clear_throttle()


# --- in-process: email routing + email failure does not break request; monthly report row
sys.path.insert(0, "/app/backend")
LOOP = asyncio.new_event_loop()


def _run(coro):
    return LOOP.run_until_complete(coro)


class _Req:
    def __init__(self):
        self.headers = {"x-forwarded-for": f"10.0.0.{uuid.uuid4().int % 250}"}
        self.client = None


class TestInProcess:
    def test_email_to_public_email_reply_to_enquirer_and_failure_safe(self):
        import motor.motor_asyncio  # noqa
        import directory as d
        d.db = motor.motor_asyncio.AsyncIOMotorClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
        import services
        services.db = d.db
        lid = _seed(email="test_public@example.com")
        calls = []

        async def ok(**kw):
            calls.append(kw)
            return "id"

        with patch.object(d.mailer, "send_email", ok):
            assert _run(d.send_lead(lid, d.Lead(**LEAD), _Req())) == {"ok": True}
        assert calls[0]["to"] == "test_public@example.com" and calls[0]["reply_to"] == LEAD["email"]
        assert "TEST_Buyer" in calls[0]["subject"] and LEAD["message"] in calls[0]["html"]

        async def boom(**kw):
            raise RuntimeError("smtp down")

        with patch.object(d.mailer, "send_email", boom):
            assert _run(d.send_lead(lid, d.Lead(**LEAD), _Req())) == {"ok": True}
        assert mdb.directory_leads.count_documents({"listing_id": lid}) == 2

    def test_monthly_report_has_quote_row(self):
        import directory as d
        lid = _seed(monthly={LAST: {"view": 4, "lead": 7}})
        sent = []

        async def fake(rec, subject, title, body):
            if rec["listing_id"].startswith("pl_TEST"):
                sent.append((rec["listing_id"], body))
            return False  # never mark report_sent_for, never email

        with patch.object(d, "_notify", fake):
            _run(d.send_monthly_reports())
        body = next(b for l, b in sent if l == lid)
        assert "Quote requests" in body and ">7<" in body


# --- most contacted badge
class TestTop:
    def test_top3_by_last_month(self):
        a = _seed(monthly={LAST: {"website": 500, "lead": 10}})
        b = _seed(monthly={LAST: {"email": 400}})
        c = _seed(monthly={LAST: {"phone": 300, "view": 99999}})
        d4 = _seed(monthly={LAST: {"website": 200}})
        cur = _seed(monthly={CUR: {"website": 10000}})
        viewonly = _seed(monthly={LAST: {"view": 100000}})
        exp = _seed(status="expired", monthly={LAST: {"website": 99999}})
        r = requests.get(f"{API}/directory", timeout=30)
        items = {i["listing_id"]: i for i in r.json()["items"]}
        assert all("monthly" not in i and "stats" not in i for i in items.values())
        assert all(isinstance(i["most_contacted"], bool) for i in items.values())
        assert items[a]["most_contacted"] and items[b]["most_contacted"] and items[c]["most_contacted"]
        assert not items[d4]["most_contacted"] and not items[cur]["most_contacted"] and not items[viewonly]["most_contacted"]
        assert exp not in items
        assert sum(i["most_contacted"] for i in items.values()) == 3
        # top is global even when filtered
        f = {i["listing_id"]: i for i in requests.get(f"{API}/directory", params={"q": d4[3:]}, timeout=30).json()["items"]}
        assert f[d4]["most_contacted"] is False
