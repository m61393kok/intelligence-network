# Re-audit regression: SEC-001 full_script stripping, SEC-002 question approval flow, non-feed audio gate
import os
import uuid
import pytest
import requests
from pymongo import MongoClient

BASE_URL = os.environ.get('REACT_APP_BACKEND_URL').rstrip('/')
ADMIN = {"Authorization": "Bearer test_admin_token"}
PAY = {"Authorization": "Bearer test_pay_token"}
FREE = {"Authorization": "Bearer test_free_token"}
IN_FEED_ID = "e652b690-266f-4270-ace3-ade137eaae15"


def _db():
    env = dict(l.strip().split("=", 1) for l in open("/app/backend/.env") if "=" in l)
    return MongoClient(env["MONGO_URL"].strip('"'))[env["DB_NAME"].strip('"')]


@pytest.fixture(scope="module")
def db():
    return _db()


@pytest.fixture(scope="module")
def created_q_ids(db):
    ids = []
    yield ids
    if ids:
        db.listener_questions.delete_many({"question_id": {"$in": ids}})


# ---- SEC-001: full_script stripped for non-admins
class TestEpisodeScript:
    def _pub_id(self):
        r = requests.get(f"{BASE_URL}/api/episodes", headers=FREE)
        assert r.status_code == 200
        eps = r.json()["episodes"]
        assert eps, "no published episodes"
        for e in eps:
            assert "full_script" not in e
        return eps[0]["episode_id"]

    def test_free_no_script(self):
        eid = self._pub_id()
        r = requests.get(f"{BASE_URL}/api/episodes/{eid}", headers=FREE)
        assert r.status_code == 200
        assert "full_script" not in r.json()

    def test_pay_no_script(self):
        eid = self._pub_id()
        r = requests.get(f"{BASE_URL}/api/episodes/{eid}", headers=PAY)
        assert r.status_code == 200
        assert "full_script" not in r.json()

    def test_admin_has_script(self):
        eid = self._pub_id()
        r = requests.get(f"{BASE_URL}/api/episodes/{eid}", headers=ADMIN)
        assert r.status_code == 200
        assert "full_script" in r.json()

    def test_anon_401(self):
        eid = self._pub_id()
        assert requests.get(f"{BASE_URL}/api/episodes/{eid}").status_code == 401


# ---- SEC-002: approval flow
class TestQuestionsApproval:
    def test_full_flow(self, created_q_ids):
        r = requests.post(f"{BASE_URL}/api/questions", headers=PAY, json={"question": "TEST_ What does the yield curve say about 2027 growth?"})
        assert r.status_code == 200, r.text
        q = r.json()
        created_q_ids.append(q["question_id"])
        assert q["status"] == "pending"
        qid = q["question_id"]

        mine = requests.get(f"{BASE_URL}/api/questions/mine", headers=PAY).json()["questions"]
        m = [x for x in mine if x["question_id"] == qid]
        assert m and m[0]["status"] == "pending" and "user_id" not in m[0]

        allq = requests.get(f"{BASE_URL}/api/questions", headers=ADMIN)
        assert allq.status_code == 200
        assert any(x["question_id"] == qid and x["status"] == "pending" for x in allq.json()["questions"])

        # non-admin forbidden
        assert requests.post(f"{BASE_URL}/api/questions/{qid}/approve", headers=PAY).status_code == 403
        assert requests.post(f"{BASE_URL}/api/questions/{qid}/approve", headers=FREE).status_code == 403
        assert requests.get(f"{BASE_URL}/api/questions", headers=PAY).status_code == 403
        assert requests.delete(f"{BASE_URL}/api/questions/{qid}", headers=PAY).status_code == 403
        assert requests.post(f"{BASE_URL}/api/questions/{qid}/approve").status_code == 401

        # approve
        r = requests.post(f"{BASE_URL}/api/questions/{qid}/approve", headers=ADMIN)
        assert r.status_code == 200 and r.json()["ok"] is True
        # already approved -> 404
        assert requests.post(f"{BASE_URL}/api/questions/{qid}/approve", headers=ADMIN).status_code == 404
        mine = requests.get(f"{BASE_URL}/api/questions/mine", headers=PAY).json()["questions"]
        assert [x for x in mine if x["question_id"] == qid][0]["status"] == "approved"
        allq = requests.get(f"{BASE_URL}/api/questions", headers=ADMIN).json()["questions"]
        assert any(x["question_id"] == qid and x["status"] == "approved" for x in allq)

        # dismiss approved
        assert requests.delete(f"{BASE_URL}/api/questions/{qid}", headers=ADMIN).status_code == 200
        assert requests.delete(f"{BASE_URL}/api/questions/{qid}", headers=ADMIN).status_code == 404
        assert requests.post(f"{BASE_URL}/api/questions/{qid}/approve", headers=ADMIN).status_code == 404
        mine = requests.get(f"{BASE_URL}/api/questions/mine", headers=PAY).json()["questions"]
        assert [x for x in mine if x["question_id"] == qid][0]["status"] == "dismissed"
        allq = requests.get(f"{BASE_URL}/api/questions", headers=ADMIN).json()["questions"]
        assert not any(x["question_id"] == qid for x in allq)

    def test_dismiss_pending(self, created_q_ids):
        r = requests.post(f"{BASE_URL}/api/questions", headers=PAY, json={"question": "TEST_ Is private credit the next shoe to drop?"})
        assert r.status_code == 200, r.text
        qid = r.json()["question_id"]
        created_q_ids.append(qid)
        assert requests.delete(f"{BASE_URL}/api/questions/{qid}", headers=ADMIN).status_code == 200

    def test_unknown_ids(self):
        u = str(uuid.uuid4())
        assert requests.post(f"{BASE_URL}/api/questions/{u}/approve", headers=ADMIN).status_code == 404
        assert requests.delete(f"{BASE_URL}/api/questions/{u}", headers=ADMIN).status_code == 404

    def test_free_cannot_ask(self):
        r = requests.post(f"{BASE_URL}/api/questions", headers=FREE, json={"question": "TEST_ free user question attempt"})
        assert r.status_code == 403


# ---- Hardening: media gate
class TestMediaGate:
    def test_in_feed_anon_200(self):
        r = requests.get(f"{BASE_URL}/api/media/episodes/{IN_FEED_ID}.mp3", headers={"Range": "bytes=0-1023"})
        assert r.status_code == 206
        assert r.headers["content-type"].startswith("audio/mpeg")

    def test_non_feed_gate(self, db):
        src = db.episodes.find_one({"episode_id": IN_FEED_ID}, {"_id": 0, "audio_path": 1})
        eid = f"TEST_{uuid.uuid4()}"
        db.episodes.insert_one({"episode_id": eid, "title": "TEST_ non-feed", "status": "draft", "audio_status": "ready",
                                "in_feed": False, "audio_path": src["audio_path"]})
        try:
            url = f"{BASE_URL}/api/media/episodes/{eid}.mp3"
            rng = {"Range": "bytes=0-1023"}
            assert requests.get(url, headers=rng).status_code == 404
            assert requests.get(url, headers={**rng, **PAY}).status_code == 404
            assert requests.get(url, headers={**rng, **FREE}).status_code == 404
            assert requests.get(url, headers=rng, cookies={"session_token": "test_pay_token"}).status_code == 404
            r = requests.get(url, headers={**rng, **ADMIN})
            assert r.status_code == 206
            r = requests.get(url, headers=rng, cookies={"session_token": "test_admin_token"})
            assert r.status_code == 206
        finally:
            db.episodes.delete_one({"episode_id": eid})
