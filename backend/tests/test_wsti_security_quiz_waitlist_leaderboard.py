# Iteration 30: CSRF middleware, Stripe webhook, AI Professor limits, quiz answer protection,
# waitlist email confirmation, weekly leaderboard, AI chat shout-out suggestion.
import hashlib
import hmac
import os
import re
from datetime import datetime, timezone

import pytest
import requests
from dotenv import dotenv_values
from pymongo import MongoClient

FE = dotenv_values("/app/frontend/.env")
BE = dotenv_values("/app/backend/.env")
BASE_URL = FE["REACT_APP_BACKEND_URL"].rstrip("/")
HOST = BASE_URL.split("://", 1)[1]
ADMIN = {"Authorization": "Bearer test_admin_token"}
PAY = {"Authorization": "Bearer test_pay_token"}
FREE = {"Authorization": "Bearer test_free_token"}
LESSON, COURSE = "SIE-M1-L1", "WSTI-SIE"
QIDS = ["SIE-M1-L1-Q1", "SIE-M1-L1-Q2", "SIE-M1-L1-Q3", "SIE-M1-L1-Q4", "SIE-M1-L1-Q5"]
KEY = dict(zip(QIDS, ["B", "B", "C", "B", "C"]))

db = MongoClient(BE["MONGO_URL"])[BE["DB_NAME"]]
TODAY = datetime.now(timezone.utc).date().isoformat()


@pytest.fixture(scope="module", autouse=True)
def approved_lesson():
    prev = db.wsti_lessons.find_one({"lesson_id": LESSON}, {"_id": 0, "status": 1})
    db.wsti_lessons.update_one({"lesson_id": LESSON}, {"$set": {"status": "approved"}})
    yield
    db.wsti_lessons.update_one({"lesson_id": LESSON}, {"$set": {"status": prev["status"]}})
    db.wsti_attempts.delete_many({"user_id": {"$in": ["test-pay-user", "test-free-user", "admin-m61393"]}, "lesson_id": LESSON})
    db.wsti_prof_usage.delete_many({"user_id": {"$in": ["test-pay-user", "test-free-user"]}, "day": TODAY})
    db.wsti_enrollments.delete_many({"user_id": "test-free-user", "course_id": COURSE, "test": True})


# ---------- SEC-001 CSRF ----------
class TestCSRF:
    def test_evil_origin_blocked(self):
        r = requests.post(f"{BASE_URL}/api/live/chat", json={"text": "x"}, headers={**PAY, "Origin": "https://evil.example.com"})
        assert r.status_code == 403 and r.json()["detail"] == "Cross-site request blocked"

    def test_null_origin_blocked(self):
        r = requests.delete(f"{BASE_URL}/api/live/chat/nope", headers={**ADMIN, "Origin": "null"})
        assert r.status_code == 403

    def test_suffix_trick_blocked(self):
        r = requests.post(f"{BASE_URL}/api/live/chat", json={"text": "x"}, headers={**PAY, "Origin": f"https://{HOST}.evil.com"})
        assert r.status_code == 403

    def test_same_origin_passes(self):
        r = requests.post(f"{BASE_URL}/api/institute/lessons/NOPE/check", json={"answers": {}}, headers={"Origin": BASE_URL})
        assert r.status_code == 404

    def test_trusted_origin_passes(self):
        r = requests.post(f"{BASE_URL}/api/institute/lessons/NOPE/check", json={"answers": {}}, headers={"Origin": "https://wallstreetterminal.net"})
        assert r.status_code == 404

    def test_get_with_evil_origin_ok(self):
        r = requests.get(f"{BASE_URL}/api/public/institute/leaderboard", headers={"Origin": "https://evil.example.com"})
        assert r.status_code == 200

    # SEC-002 webhook: no Origin passes middleware but bad signature -> 400
    def test_webhook_no_origin_bad_sig(self):
        r = requests.post(f"{BASE_URL}/api/stripe/webhook", data=b"{}", headers={"stripe-signature": "t=1,v1=bad"})
        assert r.status_code == 400, r.text


# ---------- SEC-003 AI Professor limits ----------
class TestProfessorLimits:
    def test_preview_cap_429(self):
        db.wsti_prof_usage.update_one({"user_id": "test-pay-user", "day": TODAY}, {"$set": {"n": 5}}, upsert=True)
        r = requests.post(f"{BASE_URL}/api/institute/professor", json={"course_id": COURSE, "lesson_id": LESSON, "message": "hi"}, headers=PAY, timeout=60)
        assert r.status_code == 429, r.text
        assert "enroll" in r.json()["detail"].lower() and "5" in r.json()["detail"]

    def test_enrolled_cap_429(self):
        db.wsti_enrollments.update_one({"user_id": "test-free-user", "course_id": COURSE}, {"$set": {"status": "active", "test": True}}, upsert=True)
        db.wsti_prof_usage.update_one({"user_id": "test-free-user", "day": TODAY}, {"$set": {"n": 60}}, upsert=True)
        r = requests.post(f"{BASE_URL}/api/institute/professor", json={"course_id": COURSE, "lesson_id": LESSON, "message": "hi"}, headers=FREE, timeout=60)
        assert r.status_code == 429, r.text
        assert "60" in r.json()["detail"] and "enroll" not in r.json()["detail"].lower()


# ---------- Quiz answer protection ----------
class TestQuiz:
    def test_lesson_get_hides_answers(self):
        r = requests.get(f"{BASE_URL}/api/institute/lessons/{LESSON}", headers=PAY)
        assert r.status_code == 200
        assert all("answer" not in q and "explanation" not in q for q in r.json()["questions"])
        assert "answer_key" not in r.json()

    def test_partial_422_no_answers(self):
        r = requests.post(f"{BASE_URL}/api/institute/lessons/{LESSON}/check", json={"answers": {QIDS[0]: "A"}}, headers=PAY)
        assert r.status_code == 422
        assert "Answer every question" in r.text and '"correct"' not in r.text

    def test_empty_string_answer_422(self):
        r = requests.post(f"{BASE_URL}/api/institute/lessons/{LESSON}/check", json={"answers": {**KEY, QIDS[4]: ""}}, headers=PAY)
        assert r.status_code == 422

    def test_full_then_retake(self):
        db.wsti_attempts.delete_many({"user_id": "test-pay-user", "lesson_id": LESSON})
        r1 = requests.post(f"{BASE_URL}/api/institute/lessons/{LESSON}/check", json={"answers": {**KEY, QIDS[0]: "A"}}, headers=PAY)
        assert r1.status_code == 200, r1.text
        d1 = r1.json()
        assert d1["counts_for_certificate"] is True and d1["score"] == 4 and d1["total"] == 5
        assert d1["results"][0]["correct"] == "B"
        r2 = requests.post(f"{BASE_URL}/api/institute/lessons/{LESSON}/check", json={"answers": KEY}, headers=PAY)
        assert r2.json()["counts_for_certificate"] is False and r2.json()["score"] == 5
        p = requests.get(f"{BASE_URL}/api/institute/courses/{COURSE}/progress", headers=PAY).json()
        # 5/5 retake doesn't count; 4/5 = 80% counted attempt passes
        assert p["total"] == 1 and p["passed"] == 1

    def test_progress_ignores_noncounting(self):
        db.wsti_attempts.delete_many({"user_id": "test-free-user", "lesson_id": LESSON})
        wrong = {q: "A" for q in QIDS}
        requests.post(f"{BASE_URL}/api/institute/lessons/{LESSON}/check", json={"answers": wrong}, headers=FREE)
        r = requests.post(f"{BASE_URL}/api/institute/lessons/{LESSON}/check", json={"answers": KEY}, headers=FREE)
        assert r.json()["counts_for_certificate"] is False
        p = requests.get(f"{BASE_URL}/api/institute/courses/{COURSE}/progress", headers=FREE).json()
        assert p["passed"] == 0

    def test_anonymous_full(self):
        r = requests.post(f"{BASE_URL}/api/institute/lessons/{LESSON}/check", json={"answers": KEY})
        assert r.status_code == 200 and r.json()["counts_for_certificate"] is True


# ---------- Leaderboard ----------
class TestLeaderboard:
    def test_leaderboard(self):
        requests.post(f"{BASE_URL}/api/institute/lessons/{LESSON}/check", json={"answers": KEY}, headers=ADMIN)
        d = requests.get(f"{BASE_URL}/api/public/institute/leaderboard").json()
        ws = datetime.fromisoformat(d["week_start"])
        assert ws.weekday() == 0
        names = [r["name"] for r in d["leaders"]]
        assert "Pay T." in names, d
        row = next(r for r in d["leaders"] if r["name"] == "Pay T.")
        assert row["points"] == 4 and row["accuracy"] == 80 and row["lessons"] == 1
        assert not any("m61393" in n or "Admin" in n for n in names)
        assert all(set(r) == {"rank", "name", "points", "accuracy", "lessons"} for r in d["leaders"])


# ---------- Waitlist confirmation ----------
def _tok(c, e):
    return hmac.new(BE["WEBHOOK_CRON_SECRET"].encode(), f"wsti:{c}:{e}".encode(), hashlib.sha256).hexdigest()[:32]


class TestWaitlist:
    EMAIL = "delivered+t30@resend.dev"

    def test_flow(self):
        db.wsti_notify.delete_many({"course_id": "WSTI-S7", "email": self.EMAIL})
        before = requests.get(f"{BASE_URL}/api/institute/admin/waitlist", headers=ADMIN).json()["counts"].get("WSTI-S7", 0)
        r = requests.post(f"{BASE_URL}/api/institute/courses/WSTI-S7/notify", json={"email": self.EMAIL.upper()})
        assert r.status_code == 200 and r.json()["confirmed"] is False, r.text
        row = db.wsti_notify.find_one({"course_id": "WSTI-S7", "email": self.EMAIL})
        assert row and row["confirmed"] is False
        assert requests.get(f"{BASE_URL}/api/institute/admin/waitlist", headers=ADMIN).json()["counts"].get("WSTI-S7", 0) == before
        # resend within 10 min -> still pending, no dup row
        r = requests.post(f"{BASE_URL}/api/institute/courses/WSTI-S7/notify", json={"email": self.EMAIL})
        assert r.json()["confirmed"] is False
        assert db.wsti_notify.count_documents({"course_id": "WSTI-S7", "email": self.EMAIL}) == 1
        # bad token
        assert requests.get(f"{BASE_URL}/api/public/institute/confirm", params={"c": "WSTI-S7", "e": self.EMAIL, "t": "bad"}).status_code == 400
        assert requests.post(f"{BASE_URL}/api/public/institute/confirm", data={"c": "WSTI-S7", "e": self.EMAIL, "t": "bad"}).status_code == 400
        # token for another course is rejected
        assert requests.get(f"{BASE_URL}/api/public/institute/confirm", params={"c": "WSTI-SIE", "e": self.EMAIL, "t": _tok("WSTI-S7", self.EMAIL)}).status_code == 400
        t = _tok("WSTI-S7", self.EMAIL)
        g = requests.get(f"{BASE_URL}/api/public/institute/confirm", params={"c": "WSTI-S7", "e": self.EMAIL, "t": t})
        assert g.status_code == 200 and "<form method='post'" in g.text
        assert db.wsti_notify.find_one({"course_id": "WSTI-S7", "email": self.EMAIL})["confirmed"] is False
        p = requests.post(f"{BASE_URL}/api/public/institute/confirm", data={"c": "WSTI-S7", "e": self.EMAIL, "t": t}, headers={"Origin": BASE_URL})
        assert p.status_code == 200 and "on the waitlist" in p.text
        assert db.wsti_notify.find_one({"course_id": "WSTI-S7", "email": self.EMAIL})["confirmed"] is True
        assert requests.get(f"{BASE_URL}/api/institute/admin/waitlist", headers=ADMIN).json()["counts"].get("WSTI-S7", 0) == before + 1
        db.wsti_notify.delete_many({"course_id": "WSTI-S7", "email": self.EMAIL})

    def test_invalid_email_422(self):
        assert requests.post(f"{BASE_URL}/api/institute/courses/WSTI-S7/notify", json={"email": "nope"}).status_code == 422

    def test_signed_in_confirmed(self):
        r = requests.post(f"{BASE_URL}/api/institute/courses/WSTI-S63/notify", json={"email": None}, headers=FREE)
        assert r.status_code == 200 and r.json()["confirmed"] is True
        row = db.wsti_notify.find_one({"course_id": "WSTI-S63", "email": "freetest@example.com"})
        assert row["confirmed"] is True
        db.wsti_notify.delete_one({"_id": row["_id"]})
