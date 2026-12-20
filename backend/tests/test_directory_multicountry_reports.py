# Directory: required country pick, multi-country serves, owner countries editor, sponsor audio mentions, monthly stats + monthly report emails
import asyncio
import os
import re
import sys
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
CRON = {"Authorization": f"Bearer {os.environ['WEBHOOK_CRON_SECRET']}"}
OTHER = "Other (outside Global Markets)"

mdb = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
CREATED, EPISODES, SESSIONS = [], [], []


def _seed(status="live", days=30, country="Kenya", plan="featured", user_id="test-pay-user", **kw):
    lid = f"pl_TEST{uuid.uuid4().hex[:8]}"
    now = datetime.now(timezone.utc)
    doc = {"listing_id": lid, "plan": plan, "name": f"TEST_{lid}", "category": "Legal & compliance",
           "tagline": "TEST counsel tagline", "description": "TEST description long enough for validation.",
           "website": "https://example.com", "email": "test_ads@example.com", "phone": "", "city": "Nairobi",
           "country": country, "serves": [], "user_id": user_id, "owner_email": f"test_{lid}@example.com",
           "status": status, "created_at": now.isoformat(), "approved_at": (now - timedelta(days=40)).isoformat(),
           "live_until": (now + timedelta(days=days)).isoformat(), "stats": {"view": 1}}
    doc.update(kw)
    mdb.directory_listings.insert_one(doc)
    CREATED.append(lid)
    return lid


def _episode(sponsor_id, in_feed=True, audio="ready", date="2026-11-20"):
    eid = f"TEST_ep_{uuid.uuid4().hex[:8]}"
    mdb.episodes.insert_one({"episode_id": eid, "title": f"TEST_Briefing {eid}", "briefing_date": date, "sponsor_id": sponsor_id,
                             "in_feed": in_feed, "audio_status": audio, "created_at": datetime.now(timezone.utc).isoformat(), "kind": "TEST"})
    EPISODES.append(eid)
    return eid


@pytest.fixture(scope="module", autouse=True)
def cleanup():
    yield
    mdb.directory_listings.delete_many({"listing_id": {"$in": CREATED}})
    mdb.directory_payments.delete_many({"listing_id": {"$in": CREATED}})
    mdb.episodes.delete_many({"episode_id": {"$in": EPISODES}})


BODY = {"plan": "listing", "name": "TEST_Firm Multi", "category": "Legal & compliance", "tagline": "TEST tagline here",
        "description": "TEST description that is long enough for validation.", "email": "test_firm@example.com"}


def _checkout(country, serves=None):
    r = requests.post(f"{API}/directory/checkout", headers=PAY, json={**BODY, "country": country, "serves": serves or []}, timeout=60)
    if r.status_code == 200:
        sid = re.search(r"(cs_test_[A-Za-z0-9]+)", r.json()["checkout_url"]).group(1)
        pay = mdb.directory_payments.find_one({"session_id": sid})
        CREATED.append(pay["listing_id"])
        return r, mdb.directory_listings.find_one({"listing_id": pay["listing_id"]})
    return r, None


# --- checkout country validation + serves canonicalisation
class TestCheckout:
    def test_lowercase_country_canonicalised_and_serves_cleaned(self):
        r, rec = _checkout("kenya", ["uganda", "UGANDA", "Kenya", "united republic of tanzania", "côte d’ivoire"])
        assert r.status_code == 200, r.text
        assert rec["country"] == "Kenya"
        assert rec["serves"] == ["Uganda", "United Republic of Tanzania", "Côte d’Ivoire"]
        assert rec["status"] == "pending_payment"

    def test_other_country_exact(self):
        r, rec = _checkout(OTHER, ["Kenya"])
        assert r.status_code == 200, r.text
        assert rec["country"] == OTHER and rec["serves"] == ["Kenya"]

    def test_other_country_lowercase_rejected(self):
        r, _ = _checkout(OTHER.lower())
        assert r.status_code == 422

    def test_invalid_country(self):
        r, _ = _checkout("Atlantis")
        assert r.status_code == 422 and "Pick a country from the list" in r.json()["detail"]

    def test_invalid_serves_entry(self):
        r, _ = _checkout("Kenya", ["Uganda", "Narnia"])
        assert r.status_code == 422 and "Pick a country from the list" in r.json()["detail"]

    def test_other_not_allowed_in_serves(self):
        r, _ = _checkout("Kenya", [OTHER])
        assert r.status_code == 422

    def test_serves_max_30(self):
        names = [d["name"] for d in mdb.gm_countries.find({"name": {"$ne": "Kenya"}}, {"name": 1}).limit(31)]
        r, _ = _checkout("Kenya", names)
        assert r.status_code == 422
        r, rec = _checkout("Kenya", names[:30])
        assert r.status_code == 200 and len(rec["serves"]) == 30

    def test_requires_auth(self):
        r = requests.post(f"{API}/directory/checkout", json={**BODY, "country": "Kenya"})
        assert r.status_code == 401


# --- public directory: home country OR serves
class TestPublicCountry:
    def test_match_home_or_serves_and_no_private(self):
        home = _seed(country="Uganda")
        srv = _seed(country="Kenya", serves=["Uganda", "Rwanda"], monthly={"2026-11": {"view": 4}}, report_sent_for="2026-10")
        other = _seed(country="Kenya")
        pend = _seed(country="Kenya", serves=["Uganda"], status="pending_review")
        d = requests.get(f"{API}/directory", params={"country": "uganda"}).json()
        ids = {i["listing_id"] for i in d["items"]}
        assert home in ids and srv in ids
        assert other not in ids and pend not in ids
        assert d["other_country"] == OTHER and d["max_serves"] == 30
        for i in d["items"]:
            for k in ("monthly", "report_sent_for", "stats", "owner_email", "user_id", "_id"):
                assert k not in i, k
        it = next(i for i in d["items"] if i["listing_id"] == srv)
        assert it["serves"] == ["Uganda", "Rwanda"]


# --- owner countries editor
class TestServesEdit:
    def test_owner_updates(self):
        lid = _seed(country="Kenya")
        r = requests.put(f"{API}/directory/mine/{lid}/countries", headers=PAY, json={"serves": ["uganda", "Kenya", "Uganda", "rwanda"]})
        assert r.status_code == 200, r.text
        assert r.json()["serves"] == ["Uganda", "Rwanda"]
        assert mdb.directory_listings.find_one({"listing_id": lid})["serves"] == ["Uganda", "Rwanda"]

    def test_invalid_and_too_many(self):
        lid = _seed(country="Kenya")
        assert requests.put(f"{API}/directory/mine/{lid}/countries", headers=PAY, json={"serves": ["Narnia"]}).status_code == 422
        names = [d["name"] for d in mdb.gm_countries.find({}, {"name": 1}).limit(32)]
        assert requests.put(f"{API}/directory/mine/{lid}/countries", headers=PAY, json={"serves": names}).status_code == 422

    def test_non_owner_and_pending_payment_404(self):
        lid = _seed(country="Kenya")
        assert requests.put(f"{API}/directory/mine/{lid}/countries", headers=FREE, json={"serves": ["Uganda"]}).status_code == 404
        assert requests.put(f"{API}/directory/mine/{lid}/countries", headers=ADMIN, json={"serves": ["Uganda"]}).status_code == 404
        pp = _seed(country="Kenya", status="pending_payment")
        assert requests.put(f"{API}/directory/mine/{pp}/countries", headers=PAY, json={"serves": ["Uganda"]}).status_code == 404
        assert requests.put(f"{API}/directory/mine/{lid}/countries", json={"serves": ["Uganda"]}).status_code == 401


# --- sponsor audio proof
class TestMentions:
    def test_premier_mentions(self):
        prem = _seed(plan="premier")
        feat = _seed(plan="featured")
        good = _episode(prem)
        _episode(prem, in_feed=False)
        _episode(prem, audio="processing")
        _episode(feat)
        d = requests.get(f"{API}/directory/mine", headers=PAY).json()
        assert d["other_country"] == OTHER and d["max_serves"] == 30
        items = {i["listing_id"]: i for i in d["items"]}
        assert [e["episode_id"] for e in items[prem]["mentions"]] == [good]
        m = items[prem]["mentions"][0]
        assert m["title"].startswith("TEST_Briefing") and m["briefing_date"] == "2026-11-20"
        assert items[feat]["mentions"] == []
        assert "user_id" not in items[prem]


# --- tracking writes monthly bucket
class TestTrackMonthly:
    def test_monthly_increment(self):
        lid = _seed()
        r = requests.post(f"{API}/directory/track", json={"event": "website", "listing_ids": [lid]},
                          headers={"X-Forwarded-For": f"10.9.{uuid.uuid4().int % 250}.{uuid.uuid4().int % 250}"})
        assert r.status_code == 200
        rec = mdb.directory_listings.find_one({"listing_id": lid})
        key = datetime.now(timezone.utc).strftime("%Y-%m")
        assert rec["stats"]["website"] == 1
        assert rec["monthly"][key]["website"] == 1


# --- monthly report job
LOOP = asyncio.new_event_loop()
LAST = (datetime.now(timezone.utc).replace(day=1) - timedelta(days=1)).strftime("%Y-%m")


def _run_reports(mode):
    sys.path.insert(0, "/app/backend")
    import directory
    import mailer
    sent = {}

    async def fake_notify(rec, subject, title, body):
        if rec["listing_id"] not in CREATED:
            return False  # never touch non-test listings
        sent[rec["listing_id"]] = (subject, body)
        return True

    async def failing_send(**kw):
        raise RuntimeError("simulated send failure")

    async def go():
        orig_n, orig_s = directory._notify, mailer.send_email
        try:
            if mode == "ok":
                directory._notify = fake_notify
            else:
                mailer.send_email = failing_send
            return await directory.send_monthly_reports()
        finally:
            directory._notify, mailer.send_email = orig_n, orig_s
    LOOP.run_until_complete(go())
    return sent


class TestMonthlyReports:
    def test_cron_auth(self):
        assert requests.post(f"{API}/cron/directory-monthly").status_code == 401
        assert requests.post(f"{API}/cron/directory-monthly", headers={"Authorization": "Bearer wrong"}).status_code == 401

    def test_report_logic(self):
        live = _seed(plan="premier", monthly={LAST: {"view": 12, "website": 3, "email": 2, "phone": 1}})
        exp_stats = _seed(status="expired", days=-5, monthly={LAST: {"view": 5}})
        exp_none = _seed(status="expired", days=-5)
        done = _seed(monthly={LAST: {"view": 9}}, report_sent_for=LAST)
        live_zero = _seed()
        _episode(live, date=f"{LAST}-15")
        sent = _run_reports("ok")
        names = {'live': live, 'exp_stats': exp_stats, 'exp_none': exp_none, 'done': done, 'live_zero': live_zero}
        print({k: v in sent for k, v in names.items()}, set(sent) - set(names.values()))
        assert set(sent) & set(names.values()) == {live, exp_stats, live_zero}
        subj, body = sent[live]
        assert datetime.strptime(LAST, "%Y-%m").strftime("%B %Y") in subj
        assert ">12<" in body and ">3<" in body and "Sponsor mentions in the morning briefing: <b>1</b>" in body
        assert "renew" in sent[exp_stats][1].lower()
        for lid in (live, exp_stats, live_zero):
            assert mdb.directory_listings.find_one({"listing_id": lid})["report_sent_for"] == LAST
        assert "report_sent_for" not in mdb.directory_listings.find_one({"listing_id": exp_none})
        # idempotent second run sends nothing for our listings
        assert not (set(_run_reports("ok")) & {live, exp_stats, live_zero, done})

    def test_failed_send_does_not_mark(self):
        lid = _seed(monthly={LAST: {"view": 2}})
        _run_reports("fail")
        assert "report_sent_for" not in mdb.directory_listings.find_one({"listing_id": lid})
