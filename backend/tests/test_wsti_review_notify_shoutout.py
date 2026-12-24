# WSTI review queue, notify-me, publish guard, unsubscribe, live chat shout-outs (iteration 28)
import os
import time
import pytest
import requests

BASE_URL = os.environ.get('REACT_APP_BACKEND_URL').rstrip('/')
ADMIN = {"Authorization": "Bearer test_admin_token"}
PAY = {"Authorization": "Bearer test_pay_token"}
FREE = {"Authorization": "Bearer test_free_token"}


# ---- Review queue ----
class TestReviewQueue:
    def test_queue_admin(self):
        r = requests.get(f"{BASE_URL}/api/institute/admin/review-queue", headers=ADMIN)
        assert r.status_code == 200
        ids = {x["lesson_id"]: x for x in r.json()["lessons"]}
        assert "SIE-M1-L1" in ids and "PT-M1-L1" in ids
        row = ids["PT-M1-L1"]
        assert "_id" not in row and "student_md" not in row
        assert isinstance(row["words"], int) and row["words"] > 0
        assert isinstance(row["question_count"], int)
        assert row["course_title"]

    @pytest.mark.parametrize("h", [PAY, FREE, {}])
    def test_queue_non_admin(self, h):
        r = requests.get(f"{BASE_URL}/api/institute/admin/review-queue", headers=h)
        assert r.status_code in (401, 403)

    def test_bulk_approve_non_admin(self):
        r = requests.post(f"{BASE_URL}/api/institute/admin/review-queue/approve", headers=PAY, json={"lesson_ids": ["PT-M1-L1"]})
        assert r.status_code == 403

    def test_bulk_approve_empty_list(self):
        r = requests.post(f"{BASE_URL}/api/institute/admin/review-queue/approve", headers=ADMIN, json={"lesson_ids": []})
        assert r.status_code == 422

    def test_bulk_approve_and_restore(self):
        r = requests.post(f"{BASE_URL}/api/institute/admin/review-queue/approve", headers=ADMIN,
                          json={"lesson_ids": ["PT-M1-L1", "PT-M1-L1", "TEST_NOPE"]})
        try:
            assert r.status_code == 200
            assert r.json()["approved"] == ["PT-M1-L1"]
            q = requests.get(f"{BASE_URL}/api/institute/admin/review-queue", headers=ADMIN).json()["lessons"]
            ids = [x["lesson_id"] for x in q]
            assert "PT-M1-L1" not in ids and "SIE-M1-L1" in ids
        finally:
            u = requests.post(f"{BASE_URL}/api/institute/admin/lessons/PT-M1-L1/unpublish", headers=ADMIN)
            assert u.status_code == 200
        q = requests.get(f"{BASE_URL}/api/institute/admin/review-queue", headers=ADMIN).json()["lessons"]
        assert "PT-M1-L1" in [x["lesson_id"] for x in q]


# ---- Notify / publish / unsubscribe ----
class TestNotifyPublish:
    def test_notify_anon_invalid(self):
        r = requests.post(f"{BASE_URL}/api/institute/courses/WSTI-S7/notify", json={"email": "a@b"})
        assert r.status_code == 422

    def test_notify_anon_missing(self):
        r = requests.post(f"{BASE_URL}/api/institute/courses/WSTI-S7/notify", json={})
        assert r.status_code == 422

    def test_notify_unknown_course(self):
        r = requests.post(f"{BASE_URL}/api/institute/courses/TEST_NOPE/notify", json={"email": "test_x@example.com"})
        assert r.status_code == 404

    def test_notify_signed_in(self):
        r = requests.post(f"{BASE_URL}/api/institute/courses/WSTI-S7/notify", headers=PAY, json={"email": None})
        assert r.status_code == 200 and r.json()["ok"] is True
        s = requests.get(f"{BASE_URL}/api/institute/courses/WSTI-S7/notify", headers=PAY)
        assert s.json()["notified"] is True

    def test_notify_status_anon(self):
        s = requests.get(f"{BASE_URL}/api/institute/courses/WSTI-S7/notify")
        assert s.status_code == 200 and s.json()["notified"] is False

    def test_publish_guard_no_approved(self):
        r = requests.post(f"{BASE_URL}/api/institute/admin/courses/WSTI-S7/publish", headers=ADMIN)
        assert r.status_code == 400
        assert "Approve at least one lesson" in r.json()["detail"]

    def test_publish_non_admin(self):
        r = requests.post(f"{BASE_URL}/api/institute/admin/courses/WSTI-S7/publish", headers=PAY)
        assert r.status_code == 403

    def test_unsubscribe_bad_token(self):
        r = requests.get(f"{BASE_URL}/api/public/institute/unsubscribe", params={"e": "x@y.com", "t": "bad"})
        assert r.status_code == 400

    def test_unsubscribe_missing(self):
        r = requests.get(f"{BASE_URL}/api/public/institute/unsubscribe")
        assert r.status_code == 400


# ---- Live chat shout-outs ----
class TestShoutout:
    def test_shoutout_flow(self):
        r = requests.post(f"{BASE_URL}/api/live/chat", headers=PAY, json={"text": "TEST_ what moves the 10-year yield this week?"})
        if r.status_code == 429:
            time.sleep(4)
            r = requests.post(f"{BASE_URL}/api/live/chat", headers=PAY, json={"text": "TEST_ what moves the 10-year yield this week?"})
        assert r.status_code == 200
        mid = r.json()["msg_id"]
        try:
            assert requests.post(f"{BASE_URL}/api/live/chat/{mid}/shoutout", headers=PAY).status_code == 403
            assert requests.post(f"{BASE_URL}/api/live/chat/{mid}/shoutout").status_code in (401, 403)
            p = requests.post(f"{BASE_URL}/api/live/chat/{mid}/shoutout", headers=ADMIN)
            assert p.status_code == 200 and p.json()["shoutout"] == "picked"
            lst = requests.get(f"{BASE_URL}/api/public/live/chat").json()["messages"]
            m = next(x for x in lst if x["msg_id"] == mid)
            assert m["shoutout"] == "picked" and "picked_by" not in m and "user_id" not in m
            u = requests.post(f"{BASE_URL}/api/live/chat/{mid}/shoutout", headers=ADMIN)
            assert u.json()["shoutout"] is None
        finally:
            requests.delete(f"{BASE_URL}/api/live/chat/{mid}", headers=ADMIN)
        assert requests.post(f"{BASE_URL}/api/live/chat/{mid}/shoutout", headers=ADMIN).status_code == 404
        lst = requests.get(f"{BASE_URL}/api/public/live/chat").json()["messages"]
        assert mid not in [x["msg_id"] for x in lst]

    def test_shoutout_unknown(self):
        assert requests.post(f"{BASE_URL}/api/live/chat/TEST_nope/shoutout", headers=ADMIN).status_code == 404
