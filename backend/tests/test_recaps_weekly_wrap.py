# Iteration 9: Weekly Wrap, Earnings Recaps, public market ticker, crons.yml, regression
import os
import time
import pytest
import requests
import yaml
from pymongo import MongoClient
from dotenv import dotenv_values

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL", dotenv_values("/app/frontend/.env").get("REACT_APP_BACKEND_URL")).rstrip("/")
API = f"{BASE_URL}/api"
BENV = dotenv_values("/app/backend/.env")
CRON_SECRET = BENV.get("WEBHOOK_CRON_SECRET")
H = lambda t: {"Authorization": f"Bearer {t}"}
ADMIN, MEMBER, FREE = H("test_admin_token"), H("test_pay_token"), H("test_free_token")


# ---- Public market ticker ----
def test_ticker_public():
    r = requests.get(f"{API}/markets/ticker", timeout=30)
    assert r.status_code == 200
    d = r.json()
    assert d["configured"] is True
    syms = [q["symbol"] for q in d["quotes"]]
    for s in ("SPY", "QQQ", "DIA", "IWM"):
        assert s in syms
    assert len(d["quotes"]) == 20
    assert "is_open" in d["status"]
    priced = [q for q in d["quotes"] if q.get("price") is not None]
    assert len(priced) >= 18, f"only {len(priced)} priced"


# ---- Weekly Wrap ----
def test_weekly_wrap_latest_requires_auth():
    assert requests.get(f"{API}/weekly-wrap/latest", timeout=20).status_code == 401


@pytest.mark.parametrize("hdr", [MEMBER, ADMIN, FREE])
def test_weekly_wrap_latest(hdr):
    r = requests.get(f"{API}/weekly-wrap/latest", headers=hdr, timeout=20)
    assert r.status_code == 200
    d = r.json()
    ep = d["episode"]
    assert ep["title"].startswith("Weekly Wrap · Nov 30:")
    assert ep["audio_status"] == "ready" and ep["clip_status"] == "ready"
    assert "full_script" not in ep and "_id" not in ep
    assert d["recording"] is False


def test_weekly_wrap_run_member_forbidden():
    assert requests.post(f"{API}/weekly-wrap/run", headers=MEMBER, timeout=20).status_code == 403
    assert requests.post(f"{API}/weekly-wrap/run", headers=FREE, timeout=20).status_code == 403
    assert requests.post(f"{API}/weekly-wrap/run", timeout=20).status_code == 401


def test_cron_weekly_wrap_auth():
    assert requests.post(f"{API}/cron/weekly-wrap", json={}, timeout=20).status_code == 401
    assert requests.post(f"{API}/cron/weekly-wrap", json={}, headers=H("wrong"), timeout=20).status_code == 401
    # valid secret but invalid body -> 400 proves auth passed, without starting a recording
    r = requests.post(f"{API}/cron/weekly-wrap", data="not-json", headers={**H(CRON_SECRET), "Content-Type": "application/json"}, timeout=20)
    assert r.status_code == 400


def test_cron_weekly_wrap_200_duplicate():
    """Pre-claim today's run key with a TEST doc so the 200 path does not record."""
    from zoneinfo import ZoneInfo
    from datetime import datetime
    db = MongoClient(BENV["MONGO_URL"])[BENV["DB_NAME"]]
    key = f"weekly-wrap:{datetime.now(ZoneInfo('America/New_York')).date().isoformat()}"
    if db.automation_runs.find_one({"key": key}):
        pytest.skip("real run exists for today")
    ins = db.automation_runs.insert_one({"key": key, "status": "done", "test": "TEST_iter9"})
    try:
        r = requests.post(f"{API}/cron/weekly-wrap", json={}, headers=H(CRON_SECRET), timeout=20)
        assert r.status_code == 200
        assert r.json() == {"accepted": True, "duplicate": True}
    finally:
        db.automation_runs.delete_one({"_id": ins.inserted_id})


def test_feed_contains_weekly_wrap():
    r = requests.get(f"{API}/podcast/feed.xml", timeout=20)
    assert r.status_code == 200
    assert "Weekly Wrap · Nov 30" in r.text
    assert "e652b690-266f-4270-ace3-ade137eaae15" in r.text


# ---- Earnings recaps ----
def test_member_watchlist_has_dell_and_earnings_recaps():
    r = requests.get(f"{API}/markets/earnings", headers=MEMBER, timeout=40)
    assert r.status_code == 200
    d = r.json()
    assert "DELL" in d["watchlist"]
    assert [x["symbol"] for x in d["recaps"]] == ["DELL"]
    assert d["recaps"][0]["verdict"] == "beat"


def test_recap_dell_cached():
    r = requests.get(f"{API}/markets/earnings/DELL/recap", headers=MEMBER, timeout=30)
    assert r.status_code == 200
    d = r.json()
    assert d["key"] == "DELL:2026-11-24" and d["verdict"] == "beat"
    assert d["eps_actual"] == 9.45 and d["eps_estimate"] == 6.75
    assert d["revenue_actual"] == 54937000000
    assert len(d["highlights"]) >= 1 and d["summary"]
    assert "_id" not in d


def test_recap_free_user_forbidden():
    r = requests.get(f"{API}/markets/earnings/DELL/recap", headers=FREE, timeout=20)
    assert r.status_code == 403


def test_recap_anonymous_401():
    assert requests.get(f"{API}/markets/earnings/DELL/recap", timeout=20).status_code == 401


def test_recap_no_results_404():
    # AAPL is in member watchlist but has not reported in the last week
    r = requests.get(f"{API}/markets/earnings/AAPL/recap", headers=MEMBER, timeout=40)
    assert r.status_code == 404, r.text


def test_recap_bad_symbol_400():
    r = requests.get(f"{API}/markets/earnings/BAD$$SYM/recap", headers=MEMBER, timeout=20)
    assert r.status_code in (400, 404)


# ---- crons.yml ----
def test_crons_yml():
    c = yaml.safe_load(open("/app/.emergent/crons.yml"))["crons"]
    assert len(c) == 5
    ww = next(x for x in c if x["name"] == "weekly-wrap")
    assert ww["cron"] == "30 16 * * 5" and ww["timezone"] == "America/New_York"
    assert ww["endpoint"].endswith("/api/cron/weekly-wrap") and ww["method"] == "POST" and ww["enabled"]
    assert len({x["name"] for x in c}) == 5


# ---- Regression ----
@pytest.mark.parametrize("path", ["/topics", "/clips"])
def test_studio_admin_only(path):
    assert requests.get(f"{API}{path}", headers=MEMBER, timeout=20).status_code == 403
    assert requests.get(f"{API}{path}", headers=ADMIN, timeout=20).status_code == 200


def test_markets_overview_member():
    r = requests.get(f"{API}/markets/overview", headers=MEMBER, timeout=40)
    assert r.status_code == 200
    assert len(r.json()["indexes"]) == 4


def test_membership_status():
    r = requests.get(f"{API}/auth/me", headers=MEMBER, timeout=20)
    assert r.status_code == 200
