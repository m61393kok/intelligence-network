# Iteration 18: Doing-business guides, pipeline totals/amounts, AI reply summaries, follow-up reminders, vault research schedules.
# Run: cd /app/backend && python -m pytest tests/test_business_reminders_schedules.py -p no:xdist -v  (seeds + cleans own TEST_ data)
import os
import time
from datetime import datetime, timedelta, timezone

import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv("/app/backend/.env")
load_dotenv("/app/frontend/.env")
BASE_URL = os.environ["REACT_APP_BACKEND_URL"].rstrip("/")
CRON = os.environ["WEBHOOK_CRON_SECRET"]
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
UID, TOK, PID = "TEST_it18_co", "TEST_it18_token", "TEST_prof_it18_co"
CPS = {k: f"cp_TEST_it18_{k}" for k in ("remind", "replied", "passed", "seq", "recent", "summary")}
H = lambda t: {"Authorization": f"Bearer {t}"}
CO, ADMIN, PAY, FREE = H(TOK), H("test_admin_token"), H("test_pay_token"), H("test_free_token")
now = datetime.now(timezone.utc)
STATE = {"schedules": [], "runs": []}


def ago(days):
    return (now - timedelta(days=days)).isoformat()


def seed():
    db.users.update_one({"user_id": UID}, {"$set": {"user_id": UID, "email": "delivered@resend.dev", "name": "TEST_It18", "role": "user", "created_at": now.isoformat()}}, upsert=True)
    db.user_sessions.update_one({"session_token": TOK}, {"$set": {"session_token": TOK, "user_id": UID, "created_at": now, "expires_at": now + timedelta(days=2)}}, upsert=True)
    db.match_profiles.update_one({"user_id": UID}, {"$set": {"user_id": UID, "profile_id": PID, "role": "company", "name": "TEST_It18Co", "headline": "TEST", "about": "TEST",
                                                             "sectors": ["Fintech"], "stage": "Growth", "stages": ["Growth"], "amount_min": 3000000, "amount_max": 3000000,
                                                             "region": "International", "seeking": ["investors"], "project_tier": "seeker_1",
                                                             "created_at": now.isoformat(), "updated_at": now.isoformat()}}, upsert=True)
    db.seeker_subscriptions.update_one({"stripe_subscription_id": f"sub_fake_{UID}"}, {"$set": {"user_id": UID, "lookup_key": "seeker_1_monthly", "tier": "seeker_1",
                                                                                              "status": "active", "stripe_subscription_id": f"sub_fake_{UID}", "updated_at": now.isoformat()}}, upsert=True)
    for k, cp in CPS.items():
        db.capital_providers.update_one({"provider_id": cp}, {"$set": {"provider_id": cp, "name": f"TEST_It18_{k}", "status": "approved", "category": "Venture Capital",
                                                                       "industries": ["Fintech"], "stages": ["Growth"], "check_min_usd": 1000000, "check_max_usd": 5000000,
                                                                       "hq_city": "Berlin", "hq_country": "Germany", "continents": ["Europe"], "countries": ["Germany"],
                                                                       "description": "TEST", "website": "https://example.com",
                                                                       "contact": {"email": {"value": "delivered@resend.dev", "source": "https://example.com"}}}}, upsert=True)
        db.vault_intros.update_one({"profile_id": PID, "provider_id": cp}, {"$set": {"intro_id": f"vi_TEST_it18_{k}", "profile_id": PID, "user_id": UID, "provider_id": cp,
                                                                                     "status": "approved", "created_at": now.isoformat()}}, upsert=True)
    # backdated activity for reminders
    def msg(k, kind, days, **x):
        db.crm_messages.insert_one({"message_id": f"msg_TEST_it18_{k}_{kind}", "profile_id": PID, "provider_id": CPS[k], "kind": kind, "at": ago(days), **x})
    def deal(k, stage):
        db.crm_deals.update_one({"profile_id": PID, "provider_id": CPS[k]}, {"$set": {"stage": stage, "provider": f"TEST_It18_{k}", "category": "Venture Capital",
                                                                                    "updated_at": now.isoformat(), "created_at": now.isoformat()}}, upsert=True)
    msg("remind", "email_out", 10, subject="TEST intro"); deal("remind", "Contacted")
    msg("replied", "email_out", 12, subject="TEST"); msg("replied", "reply_in", 9, body="TEST thanks"); deal("replied", "Contacted")
    msg("passed", "email_out", 10, subject="TEST"); deal("passed", "Passed")
    msg("seq", "email_out", 10, subject="TEST"); deal("seq", "Contacted")
    db.crm_enrollments.insert_one({"enrollment_id": "enr_TEST_it18", "profile_id": PID, "provider_id": CPS["seq"], "status": "active", "next_at": (now + timedelta(days=30)).isoformat()})
    msg("recent", "email_out", 3, subject="TEST"); deal("recent", "Contacted")


def clean():
    for c in ("crm_lists", "crm_notes", "crm_deals", "crm_sequences", "crm_enrollments", "crm_meetings", "crm_messages", "crm_reminders", "vault_intros", "crm_saved_searches"):
        db[c].delete_many({"profile_id": PID})
    db.capital_providers.delete_many({"provider_id": {"$in": list(CPS.values())}})
    for c in ("match_profiles", "seeker_subscriptions", "users"):
        db[c].delete_many({"user_id": UID})
    db.user_sessions.delete_many({"session_token": TOK})
    for sid in STATE["schedules"]:
        db.vault_schedules.delete_one({"schedule_id": sid})


@pytest.fixture(scope="module", autouse=True)
def data():
    clean(); seed()
    yield
    clean()


def cron(path):
    return requests.post(f"{BASE_URL}/api/cron/{path}", headers=H(CRON), timeout=30)


def wait_run(key, t=60):
    for _ in range(t):
        r = db.automation_runs.find_one({"key": key})
        if r and r.get("status") != "running":
            return r
        time.sleep(1)
    return db.automation_runs.find_one({"key": key})


# ---- Doing business ----
class TestBusiness:
    def test_kenya_business(self):
        r = requests.get(f"{BASE_URL}/api/gm/countries/ke/business", headers=PAY, timeout=90)
        assert r.status_code == 200, r.text
        d = r.json()
        codes = {i.get("code") or i.get("id") for i in (d["indicators"].get("items") if isinstance(d["indicators"], dict) else d["indicators"]) or []}
        print("indicators:", d["indicators"] if not codes else codes)
        assert d["guide"]["status"] == "ready"
        g = d["guide"]["guide"]
        assert len(g["trending_now"]) >= 3 and all(x["source"].startswith("http") for x in g["trending_now"])
        assert len(g["outlook"]) == 3
        assert d["news"] is not None

    def test_guide_free_forbidden(self):
        assert requests.post(f"{BASE_URL}/api/gm/countries/ke/business/guide", headers=FREE, timeout=30).status_code == 403
        assert requests.post(f"{BASE_URL}/api/gm/countries/ke/business/guide", timeout=30).status_code == 401

    def test_guide_cached_for_member(self):
        r = requests.post(f"{BASE_URL}/api/gm/countries/ke/business/guide", headers=PAY, timeout=30)
        assert r.status_code == 200 and r.json()["status"] == "ready"

    def test_guide_unknown_country(self):
        assert requests.post(f"{BASE_URL}/api/gm/countries/zz-nope/business/guide", headers=PAY, timeout=30).status_code == 404

    def test_global_outlook(self):
        r = requests.get(f"{BASE_URL}/api/gm/global-outlook", headers=FREE, timeout=30)
        assert r.status_code == 200 and r.json()["key"] == "global"
        assert requests.post(f"{BASE_URL}/api/gm/global-outlook", headers=FREE, timeout=30).status_code == 403


# ---- Pipeline amounts ----
class TestPipeline:
    def test_amount_persist(self):
        r = requests.put(f"{BASE_URL}/api/crm/pipeline/{CPS['summary']}", headers=CO, json={"stage": "Meeting", "amount_usd": 250000}, timeout=30)
        assert r.status_code == 200, r.text
        deals = requests.get(f"{BASE_URL}/api/crm/pipeline", headers=CO, timeout=30).json()["deals"]
        d = next(x for x in deals if x["provider_id"] == CPS["summary"])
        assert d["amount_usd"] == 250000 and d["stage"] == "Meeting"

    def test_amount_validation(self):
        r = requests.put(f"{BASE_URL}/api/crm/pipeline/{CPS['summary']}", headers=CO, json={"stage": "Meeting", "amount_usd": -5}, timeout=30)
        assert r.status_code == 422


# ---- AI reply summaries ----
class TestReplySummary:
    def test_reply_summary_and_rerun(self):
        txt = "Thanks for the deck. We like the traction. Can you send the data room link and propose two times next week for a partner call?"
        r = requests.post(f"{BASE_URL}/api/crm/conversations/{CPS['summary']}/replies", headers=CO, json={"text": txt}, timeout=30)
        assert r.status_code == 200, r.text
        m = None
        for _ in range(60):
            msgs = requests.get(f"{BASE_URL}/api/crm/conversations/{CPS['summary']}", headers=CO, timeout=30).json()["messages"]
            m = next(x for x in msgs if x["kind"] == "reply_in")
            if m.get("summary_status") != "pending":
                break
            time.sleep(3)
        print("summary:", m)
        assert m["summary_status"] == "ready" and m["summary"] and m["next_step"]
        assert m["sentiment"] in ("positive", "neutral", "negative", "unclear")
        # deal not moved backwards from Meeting
        d = next(x for x in requests.get(f"{BASE_URL}/api/crm/pipeline", headers=CO, timeout=30).json()["deals"] if x["provider_id"] == CPS["summary"])
        assert d["stage"] == "Meeting"
        r2 = requests.post(f"{BASE_URL}/api/crm/messages/{m['message_id']}/summarize", headers=CO, timeout=180)
        assert r2.status_code == 200 and r2.json()["summary_status"] == "ready"
        assert requests.post(f"{BASE_URL}/api/crm/messages/msg_nope/summarize", headers=CO, timeout=30).status_code == 404
        assert requests.post(f"{BASE_URL}/api/crm/messages/{m['message_id']}/summarize", headers=PAY, timeout=30).status_code in (403, 404)


# ---- Reminders ----
class TestReminders:
    def test_cron_auth(self):
        assert requests.post(f"{BASE_URL}/api/cron/crm-reminders", timeout=30).status_code == 401

    def test_reminders_run(self):
        key = f"crm-reminders:{datetime.now(timezone.utc):%Y-%m-%d}"
        assert db.automation_runs.find_one({"key": key}) is None, "reminder run already claimed today"
        STATE["runs"].append(key)
        r = cron("crm-reminders")
        assert r.status_code == 200 and r.json() == {"accepted": True}
        run = wait_run(key)
        print("run:", run)
        assert run["status"] == "done" and run.get("sent") == 1
        got = {x["provider_id"] for x in db.crm_reminders.find({"profile_id": PID})}
        assert got == {CPS["remind"]}, got
        assert cron("crm-reminders").json().get("duplicate") is True
        # simulate next day's run: not resent within 7 days
        db.automation_runs.delete_one({"key": key})
        assert cron("crm-reminders").status_code == 200
        run = wait_run(key)
        assert run["status"] == "done" and run.get("sent") == 0
        assert db.crm_reminders.count_documents({"profile_id": PID}) == 1


# ---- Vault schedules ----
class TestSchedules:
    def test_non_admin_forbidden(self):
        assert requests.get(f"{BASE_URL}/api/vault/admin/schedules", headers=PAY, timeout=30).status_code == 403
        assert requests.post(f"{BASE_URL}/api/vault/admin/schedules", headers=FREE, json={"category": "Venture Capital", "industry": "Fintech"}, timeout=30).status_code == 403

    def test_validation(self):
        assert requests.post(f"{BASE_URL}/api/vault/admin/schedules", headers=ADMIN, json={"category": "Venture Capital", "industry": "Fintech", "weekday": 7}, timeout=30).status_code == 422
        assert requests.post(f"{BASE_URL}/api/vault/admin/schedules", headers=ADMIN, json={"category": "Venture Capital", "industry": "Fintech", "frequency": "daily"}, timeout=30).status_code == 422

    def test_create_cron_stop(self):
        today = datetime.now(timezone.utc).weekday()
        mk = lambda wd, f="weekly": requests.post(f"{BASE_URL}/api/vault/admin/schedules", headers=ADMIN, timeout=30,
                                                  json={"category": "Venture Capital", "industry": "Fintech", "continent": "Europe", "count": 3, "frequency": f, "weekday": wd})
        due, notdue = mk(today).json(), mk((today + 1) % 7).json()
        monthly = mk(0, "monthly").json()
        for s in (due, notdue, monthly):
            STATE["schedules"].append(s["schedule_id"])
        ids = {s["schedule_id"] for s in requests.get(f"{BASE_URL}/api/vault/admin/schedules", headers=ADMIN, timeout=30).json()["schedules"]}
        assert {due["schedule_id"], notdue["schedule_id"], monthly["schedule_id"]} <= ids
        key = f"vault-schedules:{datetime.now(timezone.utc):%Y-%m-%d}"
        assert db.automation_runs.find_one({"key": key}) is None
        STATE["runs"].append(key)
        assert cron("vault-schedules").json() == {"accepted": True}
        run = wait_run(key)
        print("vault run:", run)
        assert run["status"] == "done"
        exp = 1 + (1 if datetime.now(timezone.utc).day == 1 else 0)
        assert run.get("queued") == exp
        assert db.vault_schedules.find_one({"schedule_id": due["schedule_id"]})["last_run_at"]
        assert db.vault_schedules.find_one({"schedule_id": notdue["schedule_id"]})["last_run_at"] is None
        assert db.vault_jobs.find_one({"requested_by": f"schedule:{due['schedule_id']}"})
        assert cron("vault-schedules").json().get("duplicate") is True
        for s in (due, notdue, monthly):
            assert requests.delete(f"{BASE_URL}/api/vault/admin/schedules/{s['schedule_id']}", headers=ADMIN, timeout=30).status_code == 200
        ids = {s["schedule_id"] for s in requests.get(f"{BASE_URL}/api/vault/admin/schedules", headers=ADMIN, timeout=30).json()["schedules"]}
        assert not ids & set(STATE["schedules"])
