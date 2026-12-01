# Iteration 10: public episode pages, public clips, listener questions, youtube status/connect, sector heatmap data
import os
import pytest
import requests
from pymongo import MongoClient

BASE_URL = os.environ.get('REACT_APP_BACKEND_URL', '').rstrip('/')
if not BASE_URL:
    with open('/app/frontend/.env') as f:
        for line in f:
            if line.startswith('REACT_APP_BACKEND_URL='):
                BASE_URL = line.split('=', 1)[1].strip().rstrip('/')
API = f"{BASE_URL}/api"
ENV = {}
with open('/app/backend/.env') as f:
    for line in f:
        if '=' in line:
            k, v = line.strip().split('=', 1)
            ENV[k] = v.strip('"')
ADMIN = {"Authorization": "Bearer test_admin_token"}
PAY = {"Authorization": "Bearer test_pay_token"}
FREE = {"Authorization": "Bearer test_free_token"}
WRAP_ID = "e652b690-266f-4270-ace3-ade137eaae15"
STUDIO_ID = "b489c877-fe02-4ada-85a9-3e5ea13eb0b8"
CREATED = []


@pytest.fixture(scope="module", autouse=True)
def cleanup():
    yield
    if CREATED:
        db = MongoClient(ENV["MONGO_URL"])[ENV["DB_NAME"]]
        db.listener_questions.delete_many({"question_id": {"$in": CREATED}})


# ---- Public episodes ----
class TestPublicEpisodes:
    def test_list_anonymous(self):
        r = requests.get(f"{API}/public/episodes", timeout=20)
        assert r.status_code == 200
        eps = r.json()["episodes"]
        assert len(eps) > 0
        for e in eps:
            assert e["kind"] in ("briefing", "weekly_wrap")
            assert "full_script" not in e
        assert STUDIO_ID not in [e["episode_id"] for e in eps]

    def test_detail_weekly_wrap(self):
        r = requests.get(f"{API}/public/episodes/{WRAP_ID}", timeout=20)
        assert r.status_code == 200
        d = r.json()
        assert d["episode_id"] == WRAP_ID and d["kind"] == "weekly_wrap"
        assert d["has_clip"] is True
        assert "full_script" not in d and "clip_status" not in d
        assert isinstance(d["listener_questions"], list)

    def test_studio_episode_404(self):
        assert requests.get(f"{API}/public/episodes/{STUDIO_ID}", timeout=20).status_code == 404

    def test_unknown_404(self):
        assert requests.get(f"{API}/public/episodes/nope-123", timeout=20).status_code == 404

    def test_clip_anonymous(self):
        r = requests.get(f"{API}/public/clips/{WRAP_ID}.mp4", timeout=60)
        assert r.status_code == 200
        assert r.headers["content-type"].startswith("video/mp4")
        assert len(r.content) > 10000

    def test_clip_studio_404(self):
        assert requests.get(f"{API}/public/clips/{STUDIO_ID}.mp4", timeout=20).status_code == 404

    def test_audio_anonymous(self):
        r = requests.get(f"{API}/media/episodes/{WRAP_ID}.mp3", headers={"Range": "bytes=0-1023"}, timeout=60)
        assert r.status_code in (200, 206)
        assert "audio" in r.headers.get("content-type", "")


# ---- Listener questions ----
class TestQuestions:
    def test_free_403(self):
        r = requests.post(f"{API}/questions", json={"question": "What about the Fed next week?"}, headers=FREE, timeout=20)
        assert r.status_code == 403

    def test_anon_401(self):
        assert requests.post(f"{API}/questions", json={"question": "What about the Fed next week?"}, timeout=20).status_code == 401

    def test_validation(self):
        assert requests.post(f"{API}/questions", json={"question": "x" * 9}, headers=PAY, timeout=20).status_code == 422
        assert requests.post(f"{API}/questions", json={"question": "x" * 281}, headers=PAY, timeout=20).status_code == 422

    def test_list_admin_only(self):
        assert requests.get(f"{API}/questions", headers=PAY, timeout=20).status_code == 403
        assert requests.get(f"{API}/questions", headers=FREE, timeout=20).status_code == 403
        r = requests.get(f"{API}/questions", headers=ADMIN, timeout=20)
        assert r.status_code == 200 and isinstance(r.json()["questions"], list)

    def test_dismiss_admin_only(self):
        assert requests.delete(f"{API}/questions/abc", headers=PAY, timeout=20).status_code == 403

    def test_create_ratelimit_dismiss(self):
        mine = requests.get(f"{API}/questions/mine", headers=PAY, timeout=20).json()["questions"]
        existing = len(mine)
        ids = []
        for i in range(max(0, 3 - existing)):
            r = requests.post(f"{API}/questions", json={"question": f"TEST_   question   number {i} about rates?"}, headers=PAY, timeout=20)
            assert r.status_code == 200, r.text
            d = r.json()
            CREATED.append(d["question_id"]); ids.append(d["question_id"])
            assert d["status"] == "pending" and d["question"] == f"TEST_ question number {i} about rates?"
            assert "_id" not in d
        r = requests.post(f"{API}/questions", json={"question": "TEST_ fourth question should fail"}, headers=PAY, timeout=20)
        assert r.status_code == 429
        mine = requests.get(f"{API}/questions/mine", headers=PAY, timeout=20).json()["questions"]
        assert all(i in [q["question_id"] for q in mine] for i in ids)
        assert all("user_id" not in q for q in mine)
        if not ids:
            pytest.skip("member already at weekly limit; nothing created to dismiss")
        pend = requests.get(f"{API}/questions", headers=ADMIN, timeout=20).json()["questions"]
        assert ids[0] in [q["question_id"] for q in pend]
        assert requests.delete(f"{API}/questions/{ids[0]}", headers=ADMIN, timeout=20).status_code == 200
        # iteration 11: queue only returns pending+approved; dismissed shows on member's /mine
        queue = requests.get(f"{API}/questions", headers=ADMIN, timeout=20).json()["questions"]
        assert ids[0] not in [q["question_id"] for q in queue]
        mine = requests.get(f"{API}/questions/mine", headers=PAY, timeout=20).json()["questions"]
        assert [q for q in mine if q["question_id"] == ids[0]][0]["status"] == "dismissed"


# ---- YouTube + ticker sectors ----
class TestYouTubeAndSectors:
    def test_youtube_status(self):
        r = requests.get(f"{API}/youtube/status", params={"origin_url": BASE_URL}, headers=ADMIN, timeout=20)
        assert r.status_code == 200 and r.json()["credentials_configured"] is True

    def test_youtube_connect(self):
        r = requests.post(f"{API}/youtube/connect", json={"origin_url": BASE_URL}, headers=ADMIN, timeout=20)
        assert r.status_code == 200 and r.json()["auth_url"].startswith("https://accounts.google.com")

    def test_youtube_member_403(self):
        assert requests.get(f"{API}/youtube/status", params={"origin_url": BASE_URL}, headers=PAY, timeout=20).status_code == 403

    def test_ticker_sectors(self):
        r = requests.get(f"{API}/markets/ticker", timeout=30)
        assert r.status_code == 200
        s = r.json()["sectors"]
        assert len(s) == 11 and all(x["symbol"].startswith("XL") and x["name"] for x in s)
