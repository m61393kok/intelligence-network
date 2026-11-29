# Tests: briefing clips, alert settings (3 email switches), earnings previews, earnings cron, crons.yml
import os
import pytest
import requests
import yaml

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
CLIP_EP = "95bc131b-d3fe-441c-8b41-8281a34183f6"
NOCLIP_EP = "edaf3c09-b51a-4ca6-b45b-3527c8a5e75d"


# ---- Briefing clips ----
class TestClips:
    def test_latest_briefing_clip_ready(self):
        r = requests.get(f"{API}/briefings?limit=1", headers=PAY, timeout=20)
        assert r.status_code == 200
        b = r.json()["briefings"][0]
        assert b["episode_id"] == CLIP_EP
        assert b["title"].startswith("Market Open Briefing")
        assert b["clip_status"] == "ready"

    def test_clip_download_member(self):
        r = requests.get(f"{API}/media/clips/{CLIP_EP}.mp4", headers=PAY, timeout=60)
        assert r.status_code == 200
        assert r.headers["content-type"].startswith("video/mp4")
        assert "attachment" in r.headers.get("content-disposition", "")
        assert 500_000 < len(r.content) < 5_000_000
        assert r.content[4:8] == b"ftyp"

    def test_clip_download_free_user(self):
        r = requests.get(f"{API}/media/clips/{CLIP_EP}.mp4", headers=FREE, timeout=60)
        assert r.status_code == 200

    def test_clip_download_no_auth_401(self):
        assert requests.get(f"{API}/media/clips/{CLIP_EP}.mp4", timeout=20).status_code == 401

    def test_clip_missing_404(self):
        assert requests.get(f"{API}/media/clips/{NOCLIP_EP}.mp4", headers=PAY, timeout=20).status_code == 404

    @pytest.mark.parametrize("hdr", [PAY, FREE])
    def test_make_clip_non_admin_403(self, hdr):
        r = requests.post(f"{API}/briefings/{NOCLIP_EP}/clip", headers=hdr, timeout=20)
        assert r.status_code == 403

    def test_make_clip_unknown_404(self):
        r = requests.post(f"{API}/briefings/does-not-exist/clip", headers=ADMIN, timeout=20)
        assert r.status_code == 404


# ---- Alert settings: three switches ----
class TestAlertSettings:
    def test_member_partial_updates_persist(self):
        orig = requests.get(f"{API}/alerts/settings", headers=PAY, timeout=20).json()
        assert orig["eligible"] is True
        try:
            for key in ("briefing_email", "enabled", "earnings_email"):
                before = requests.get(f"{API}/alerts/settings", headers=PAY, timeout=20).json()
                r = requests.put(f"{API}/alerts/settings", json={key: not before[key]}, headers=PAY, timeout=20)
                assert r.status_code == 200
                after = requests.get(f"{API}/alerts/settings", headers=PAY, timeout=20).json()
                assert after[key] == (not before[key])
                for other in {"briefing_email", "enabled", "earnings_email"} - {key}:
                    assert after[other] == before[other], f"{other} changed by partial update of {key}"
        finally:
            requests.put(f"{API}/alerts/settings", json={k: orig[k] for k in ("briefing_email", "enabled", "earnings_email")}, headers=PAY, timeout=20)

    @pytest.mark.parametrize("key", ["briefing_email", "enabled", "earnings_email"])
    def test_free_true_403(self, key):
        r = requests.put(f"{API}/alerts/settings", json={key: True}, headers=FREE, timeout=20)
        assert r.status_code == 403

    def test_free_false_ok(self):
        r = requests.put(f"{API}/alerts/settings", json={"briefing_email": False, "earnings_email": False}, headers=FREE, timeout=20)
        assert r.status_code == 200
        d = r.json()
        assert d["eligible"] is False and d["briefing_email"] is False


# ---- Earnings previews ----
class TestEarnings:
    def test_earnings_has_preview_and_crm(self):
        r = requests.get(f"{API}/markets/earnings", headers=PAY, timeout=30)
        assert r.status_code == 200
        items = r.json()["items"]
        assert all("has_preview" in i for i in items)
        crm = [i for i in items if i["symbol"] == "CRM"]
        assert crm, items
        assert crm[0]["date"] == "2026-12-02"

    def test_crm_preview(self):
        r = requests.get(f"{API}/markets/earnings/CRM/preview", headers=PAY, timeout=90)
        assert r.status_code == 200
        d = r.json()
        assert d["symbol"] == "CRM" and d["headline"] and d["setup"]
        assert isinstance(d["what_to_watch"], list) and len(d["what_to_watch"]) >= 1
        assert d["bull_case"] and d["bear_case"]
        assert "_id" not in d

    def test_crm_has_preview_true_after(self):
        items = requests.get(f"{API}/markets/earnings", headers=PAY, timeout=30).json()["items"]
        assert [i for i in items if i["symbol"] == "CRM"][0]["has_preview"] is True

    def test_aapl_not_reporting_404(self):
        r = requests.get(f"{API}/markets/earnings/AAPL/preview", headers=PAY, timeout=30)
        assert r.status_code == 404

    def test_preview_no_auth_401(self):
        assert requests.get(f"{API}/markets/earnings/CRM/preview", timeout=20).status_code == 401


# ---- Earnings cron + crons.yml ----
class TestEarningsCron:
    def test_no_auth_401(self):
        assert requests.post(f"{API}/cron/earnings-previews", json={}, timeout=20).status_code == 401

    def test_wrong_bearer_401(self):
        r = requests.post(f"{API}/cron/earnings-previews", json={}, headers={"Authorization": "Bearer nope"}, timeout=20)
        assert r.status_code == 401

    def test_duplicate_200(self):
        r = requests.post(f"{API}/cron/earnings-previews", json={}, headers=CRON, timeout=20)
        assert r.status_code == 200
        assert r.json().get("accepted") is True

    def test_crons_yml(self):
        cfg = yaml.safe_load(open('/app/.emergent/crons.yml'))
        names = {c["name"] for c in cfg["crons"]}
        assert names == {"briefing-0830", "briefing-0900", "price-alerts-close", "earnings-previews"}
        assert all(c["timezone"] == "America/New_York" and c["method"] == "POST" for c in cfg["crons"])
