# WSTI certificates, launch offer countdown, live question archive (iteration 29)
# Pre-req (done by tester in mongo): PT-M1-L1 approved, WSTI-PT published_at=now, notify row for delivered@resend.dev
import os
import pytest
import requests

BASE_URL = os.environ.get('REACT_APP_BACKEND_URL').rstrip('/')
ADMIN = {"Authorization": "Bearer test_admin_token"}
PAY = {"Authorization": "Bearer test_pay_token"}
FREE = {"Authorization": "Bearer test_free_token"}
C = "WSTI-PT"
L = "PT-M1-L1"


# --- Launch offer ---
class TestOffer:
    def test_offer_for_waitlist_user(self):
        r = requests.get(f"{BASE_URL}/api/institute/courses/{C}", headers=PAY)
        assert r.status_code == 200
        d = r.json()
        if d["enrolled"]:
            pytest.skip("pay user already enrolled")
        assert d["offer"] is not None
        assert d["offer"]["off_usd"] == 50
        assert d["offer"]["price_usd"] == 349.99
        assert "ends_at" in d["offer"]

    def test_no_offer_non_waitlist(self):
        d = requests.get(f"{BASE_URL}/api/institute/courses/{C}", headers=FREE).json()
        assert d["offer"] is None

    def test_no_offer_anonymous(self):
        d = requests.get(f"{BASE_URL}/api/institute/courses/{C}").json()
        assert d["offer"] is None


# --- Certificates ---
class TestCertificates:
    def test_claim_requires_auth(self):
        r = requests.post(f"{BASE_URL}/api/institute/courses/{C}/certificate")
        assert r.status_code == 401

    def test_non_enrolled_claim_403(self):
        r = requests.post(f"{BASE_URL}/api/institute/courses/{C}/certificate", headers=FREE)
        assert r.status_code == 403

    def test_bad_cert_404(self):
        r = requests.get(f"{BASE_URL}/api/public/certificates/bad")
        assert r.status_code == 404

    def test_admin_sees_answer_key(self):
        d = requests.get(f"{BASE_URL}/api/institute/lessons/{L}", headers=ADMIN).json()
        assert len(d["answer_key"]) == 5
        assert all("answer" in q for q in d["answer_key"])

    def test_pay_lesson_hides_answers(self):
        d = requests.get(f"{BASE_URL}/api/institute/lessons/{L}", headers=PAY).json()
        assert "answer_key" not in d
        assert all("answer" not in q for q in d["questions"])

    def test_progress_unauth_401(self):
        r = requests.get(f"{BASE_URL}/api/institute/courses/{C}/progress")
        assert r.status_code == 401


# --- Full certificate flow (enroll via mongo, fail, pass, claim, idempotent, public verify) ---
def test_certificate_flow():
    from pymongo import MongoClient
    from dotenv import dotenv_values
    env = dotenv_values("/app/backend/.env")
    db = MongoClient(env["MONGO_URL"])[env["DB_NAME"]]
    db.wsti_enrollments.update_one({"user_id": "test-pay-user", "course_id": C}, {"$set": {"status": "active"}}, upsert=True)
    p = requests.get(f"{BASE_URL}/api/institute/courses/{C}/progress", headers=PAY).json()
    assert p["total"] == 1 and p["passed"] == 0 and p["eligible"] is False and p["cert_id"] is None
    assert requests.get(f"{BASE_URL}/api/institute/courses/{C}", headers=PAY).json()["offer"] is None  # enrolled -> no offer
    r = requests.post(f"{BASE_URL}/api/institute/courses/{C}/certificate", headers=PAY)
    assert r.status_code == 400, r.text
    key = {q["id"]: q["answer"] for q in requests.get(f"{BASE_URL}/api/institute/lessons/{L}", headers=ADMIN).json()["answer_key"]}
    # 3/5 = 60% -> not passed
    ids = list(key)
    wrong = {i: ("A" if key[i] != "A" else "B") for i in ids[:2]}
    r = requests.post(f"{BASE_URL}/api/institute/lessons/{L}/check", headers=PAY, json={"answers": {**key, **wrong}})
    assert r.json()["score"] == 3
    assert requests.get(f"{BASE_URL}/api/institute/courses/{C}/progress", headers=PAY).json()["passed"] == 0
    # 4/5 = 80% -> pass
    r = requests.post(f"{BASE_URL}/api/institute/lessons/{L}/check", headers=PAY, json={"answers": {**key, **{ids[0]: wrong[ids[0]]}}})
    assert r.json()["score"] == 4
    p = requests.get(f"{BASE_URL}/api/institute/courses/{C}/progress", headers=PAY).json()
    assert p["passed"] == 1 and p["eligible"] is True
    r1 = requests.post(f"{BASE_URL}/api/institute/courses/{C}/certificate", headers=PAY)
    assert r1.status_code == 200
    cid = r1.json()["cert_id"]
    assert cid.startswith("WSTI-")
    r2 = requests.post(f"{BASE_URL}/api/institute/courses/{C}/certificate", headers=PAY)
    assert r2.json()["cert_id"] == cid
    v = requests.get(f"{BASE_URL}/api/public/certificates/{cid}").json()
    assert "user_id" not in v and v["course_title"] == "Professional Trading (Skills)" and v["lessons"] == 1 and v["name"]
    assert requests.get(f"{BASE_URL}/api/institute/courses/{C}/progress", headers=PAY).json()["cert_id"] == cid


# --- Live question archive ---
class TestQuestionArchive:
    def test_question_page(self):
        r = requests.get(f"{BASE_URL}/api/public/live/questions/lc_test_archive")
        assert r.status_code == 200
        d = r.json()
        assert d["text"].startswith("What does a strong dollar")
        assert "ALEX MERCER" in d["answer_excerpt"]
        assert d["episode"]["has_clip"] is True
        assert "user_id" not in d

    def test_unknown_404(self):
        assert requests.get(f"{BASE_URL}/api/public/live/questions/nope_xyz").status_code == 404

    def test_shoutouts_include_archive(self):
        d = requests.get(f"{BASE_URL}/api/public/live/shoutouts").json()
        assert any(m["msg_id"] == "lc_test_archive" for m in d["shoutouts"])
