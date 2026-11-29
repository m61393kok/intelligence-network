# Automation feature tests: cron briefing/price-alerts, briefings, price alerts settings/preview, earnings, filing explainers
import os
import time
import pytest
import requests

BASE_URL = os.environ.get('REACT_APP_BACKEND_URL', '').rstrip('/')
if not BASE_URL:
    with open('/app/frontend/.env') as f:
        for line in f:
            if line.startswith('REACT_APP_BACKEND_URL='):
                BASE_URL = line.split('=', 1)[1].strip().rstrip('/')
API = f"{BASE_URL}/api"
SECRET = None
with open('/app/backend/.env') as f:
    for line in f:
        if line.startswith('WEBHOOK_CRON_SECRET='):
            SECRET = line.split('=', 1)[1].strip().strip('"')
ADMIN = {"Authorization": "Bearer test_admin_token"}
PAY = {"Authorization": "Bearer test_pay_token"}
FREE = {"Authorization": "Bearer test_free_token"}
CRON = {"Authorization": f"Bearer {SECRET}", "Content-Type": "application/json"}


# ---- Cron endpoints ----
class TestCron:
    @pytest.mark.parametrize("path", ["/cron/briefing", "/cron/price-alerts"])
    def test_no_auth_401(self, path):
        assert requests.post(f"{API}{path}", json={}, timeout=20).status_code == 401

    @pytest.mark.parametrize("path", ["/cron/briefing", "/cron/price-alerts"])
    def test_wrong_bearer_401(self, path):
        r = requests.post(f"{API}{path}", json={}, headers={"Authorization": "Bearer wrong"}, timeout=20)
        assert r.status_code == 401

    @pytest.mark.parametrize("path", ["/cron/briefing", "/cron/price-alerts"])
    def test_invalid_json_400(self, path):
        r = requests.post(f"{API}{path}", data="not-json{", headers=CRON, timeout=20)
        assert r.status_code == 400

    def test_briefing_duplicate(self):
        t = time.time()
        r = requests.post(f"{API}/cron/briefing", json={"schedule_id": "briefing-0830"}, headers=CRON, timeout=20)
        assert r.status_code == 200
        assert time.time() - t < 10
        d = r.json()
        assert d.get("accepted") is True and d.get("duplicate") is True, d

    def test_price_alerts_duplicate(self):
        r = requests.post(f"{API}/cron/price-alerts", json={}, headers=CRON, timeout=20)
        assert r.status_code == 200
        assert r.json().get("duplicate") is True, r.json()


# ---- Briefings ----
class TestBriefings:
    @pytest.mark.parametrize("hdr", [PAY, FREE])
    def test_run_forbidden_non_admin(self, hdr):
        r = requests.post(f"{API}/briefings/run", json={"slot": "briefing-0830"}, headers=hdr, timeout=20)
        assert r.status_code == 403

    def test_run_unknown_slot_400(self):
        r = requests.post(f"{API}/briefings/run", json={"slot": "bogus"}, headers=ADMIN, timeout=20)
        assert r.status_code == 400

    def test_list_briefings(self):
        r = requests.get(f"{API}/briefings?limit=1", headers=FREE, timeout=20)
        assert r.status_code == 200
        d = r.json()
        assert isinstance(d["recording"], bool)
        b = d["briefings"][0]
        assert b["kind"] == "briefing" and b["audio_status"] == "ready" and b["in_feed"] is True
        assert "full_script" not in b and "_id" not in b

    def test_list_requires_auth(self):
        assert requests.get(f"{API}/briefings", timeout=20).status_code == 401

    def test_feed_contains_briefing(self):
        b = requests.get(f"{API}/briefings?limit=1", headers=FREE, timeout=20).json()["briefings"][0]
        feed = requests.get(f"{API}/podcast/feed.xml", timeout=30)
        assert feed.status_code == 200
        assert b["episode_id"] in feed.text
        assert "Pre-Bell Update" in feed.text

    def test_briefing_audio_served(self):
        b = requests.get(f"{API}/briefings?limit=1", headers=FREE, timeout=20).json()["briefings"][0]
        r = requests.head(f"{API}/media/episodes/{b['episode_id']}.mp3", timeout=30)
        assert r.status_code == 200


# ---- Price alerts ----
class TestAlerts:
    def test_free_not_eligible(self):
        d = requests.get(f"{API}/alerts/settings", headers=FREE, timeout=20).json()
        assert d["eligible"] is False and d["threshold"] == 5.0

    def test_member_and_admin_eligible(self):
        d = requests.get(f"{API}/alerts/settings", headers=PAY, timeout=20).json()
        assert d["eligible"] is True and d["email"] == "delivered@resend.dev"
        assert requests.get(f"{API}/alerts/settings", headers=ADMIN, timeout=20).json()["eligible"] is True

    def test_free_enable_403(self):
        r = requests.put(f"{API}/alerts/settings", json={"enabled": True}, headers=FREE, timeout=20)
        assert r.status_code == 403

    def test_free_disable_ok(self):
        r = requests.put(f"{API}/alerts/settings", json={"enabled": False}, headers=FREE, timeout=20)
        assert r.status_code == 200

    def test_free_preview_403(self):
        assert requests.post(f"{API}/alerts/preview", headers=FREE, timeout=20).status_code == 403

    def test_member_toggle_persist(self):
        orig = requests.get(f"{API}/alerts/settings", headers=PAY, timeout=20).json()["enabled"]
        try:
            for val in (not orig, orig):
                assert requests.put(f"{API}/alerts/settings", json={"enabled": val}, headers=PAY, timeout=20).status_code == 200
                assert requests.get(f"{API}/alerts/settings", headers=PAY, timeout=20).json()["enabled"] is val
        finally:
            requests.put(f"{API}/alerts/settings", json={"enabled": orig}, headers=PAY, timeout=20)

    def test_put_invalid_body_422(self):
        # partial updates: {} is a no-op (200); non-bool value is 422
        assert requests.put(f"{API}/alerts/settings", json={}, headers=PAY, timeout=20).status_code == 200
        assert requests.put(f"{API}/alerts/settings", json={"enabled": "maybe"}, headers=PAY, timeout=20).status_code == 422


# ---- Earnings ----
class TestEarnings:
    def test_earnings_filtered_to_watchlist(self):
        r = requests.get(f"{API}/markets/earnings", headers=FREE, timeout=30)
        assert r.status_code == 200
        d = r.json()
        watch = set(d["watchlist"])
        assert all(e["symbol"] in watch for e in d["items"])

    def test_earnings_auth(self):
        assert requests.get(f"{API}/markets/earnings", timeout=20).status_code == 401


# ---- Filing explainers ----
class TestExplain:
    @pytest.mark.parametrize("url", ["https://evil.com/Archives/edgar/data/1/x.htm",
                                     "http://www.sec.gov/Archives/edgar/data/1/x.htm",
                                     "https://www.sec.gov/cgi-bin/browse-edgar?action=x",
                                     "https://www.sec.gov.evil.com/Archives/edgar/data/1/x.htm"])
    def test_rejects_non_sec(self, url):
        r = requests.post(f"{API}/markets/filings/explain", json={"url": url}, headers=FREE, timeout=20)
        assert r.status_code == 400

    def test_requires_auth(self):
        r = requests.post(f"{API}/markets/filings/explain", json={"url": "https://www.sec.gov/Archives/edgar/data/1/x.htm"}, timeout=20)
        assert r.status_code == 401

    def test_explain_and_cache(self):
        items = requests.get(f"{API}/markets/filings?form=8-K", headers=FREE, timeout=60).json()["items"]
        url = items[0]["url"]
        t = time.time()
        r = requests.post(f"{API}/markets/filings/explain", json={"url": url}, headers=FREE, timeout=120)
        assert r.status_code == 200, r.text
        d = r.json()
        for k in ("headline", "what_happened", "why_it_matters", "takeaway"):
            assert isinstance(d[k], str) and d[k]
        assert isinstance(d["key_numbers"], list)
        print(f"first explain {time.time()-t:.1f}s")
        t = time.time()
        r2 = requests.post(f"{API}/markets/filings/explain", json={"url": url}, headers=PAY, timeout=60)
        assert r2.status_code == 200 and r2.json()["headline"] == d["headline"]
        assert time.time() - t < 3
