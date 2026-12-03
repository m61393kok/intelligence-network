# Iteration 12: Episode archive (GET /api/public/episodes) + Live On-Air light (GET /api/public/on-air)
import os
import uuid
from datetime import datetime, timezone, timedelta

import pytest
import requests
from pymongo import MongoClient

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/")
mongo = MongoClient(os.environ.get("MONGO_URL", "mongodb://localhost:27017"))
runs = mongo["test_database"]["automation_runs"]


def _other_running():
    since = (datetime.now(timezone.utc) - timedelta(minutes=20)).isoformat()
    return runs.count_documents({"status": "running", "started_at": {"$gt": since},
                                 "key": {"$regex": "briefing|weekly-wrap"}, "key_owner": {"$ne": "T1"}})


# ---- Public episodes archive ----
class TestPublicEpisodes:
    def test_default_list(self):
        r = requests.get(f"{BASE_URL}/api/public/episodes")
        assert r.status_code == 200
        d = r.json()
        assert isinstance(d["total"], int) and d["total"] == 3
        assert len(d["episodes"]) == 3
        for e in d["episodes"]:
            assert e["kind"] in ("briefing", "weekly_wrap")
            assert "full_script" not in e and "_id" not in e
            assert e["episode_id"] and e["title"]

    def test_sorted_desc(self):
        eps = requests.get(f"{BASE_URL}/api/public/episodes").json()["episodes"]
        dates = [e.get("feed_published_at") or "" for e in eps]
        assert dates == sorted(dates, reverse=True)

    @pytest.mark.parametrize("kind,count", [("briefing", 2), ("weekly_wrap", 1), ("studio", 3), ("bogus", 3)])
    def test_kind_filter(self, kind, count):
        d = requests.get(f"{BASE_URL}/api/public/episodes", params={"kind": kind}).json()
        assert d["total"] == count
        assert len(d["episodes"]) == count
        if kind in ("briefing", "weekly_wrap"):
            assert all(e["kind"] == kind for e in d["episodes"])
        else:
            assert all(e["kind"] in ("briefing", "weekly_wrap") for e in d["episodes"])

    def test_limit_skip(self):
        allep = requests.get(f"{BASE_URL}/api/public/episodes").json()["episodes"]
        d = requests.get(f"{BASE_URL}/api/public/episodes", params={"limit": 1, "skip": 1}).json()
        assert len(d["episodes"]) == 1 and d["total"] == 3
        assert d["episodes"][0]["episode_id"] == allep[1]["episode_id"]
        d2 = requests.get(f"{BASE_URL}/api/public/episodes", params={"skip": 10}).json()
        assert d2["episodes"] == [] and d2["total"] == 3

    @pytest.mark.parametrize("params", [{"limit": 0}, {"limit": 51}, {"skip": -1}, {"limit": "abc"}])
    def test_invalid_params(self, params):
        r = requests.get(f"{BASE_URL}/api/public/episodes", params=params)
        assert r.status_code == 422

    def test_limit_bounds_ok(self):
        assert requests.get(f"{BASE_URL}/api/public/episodes", params={"limit": 50}).status_code == 200
        assert requests.get(f"{BASE_URL}/api/public/episodes", params={"limit": 1}).status_code == 200


# ---- On-air endpoint ----
class TestOnAir:
    created = []

    @classmethod
    def teardown_class(cls):
        for k in cls.created:
            runs.delete_one({"key": k})

    def _insert(self, key, started_at):
        runs.insert_one({"key": key, "status": "running", "started_at": started_at, "key_owner": "T1"})
        self.created.append(key)

    def _cleanup(self, key):
        runs.delete_one({"key": key})

    def test_off_state(self):
        if _other_running():
            pytest.skip("Another running briefing doc exists (concurrent tester) - cannot verify off state")
        d = requests.get(f"{BASE_URL}/api/public/on-air").json()
        assert d == {"on_air": False, "label": None}

    def test_briefing_on(self):
        key = f"TEST-T1-briefing-onair-{uuid.uuid4().hex[:6]}"
        self._insert(key, datetime.now(timezone.utc).isoformat())
        d = requests.get(f"{BASE_URL}/api/public/on-air").json()
        assert d["on_air"] is True
        if not _other_running():
            assert d["label"] == "Market Open Briefing"
        self._cleanup(key)

    def test_stale_running_is_off(self):
        if _other_running():
            pytest.skip("Another running doc exists")
        key = f"TEST-T1-briefing-stale-{uuid.uuid4().hex[:6]}"
        self._insert(key, (datetime.now(timezone.utc) - timedelta(minutes=25)).isoformat())
        d = requests.get(f"{BASE_URL}/api/public/on-air").json()
        assert d["on_air"] is False
        self._cleanup(key)

    def test_weekly_wrap_label(self):
        if _other_running():
            pytest.skip("Another running doc exists")
        key = f"TEST-T1-weekly-wrap-onair-{uuid.uuid4().hex[:6]}"
        self._insert(key, datetime.now(timezone.utc).isoformat())
        d = requests.get(f"{BASE_URL}/api/public/on-air").json()
        assert d == {"on_air": True, "label": "Weekly Wrap"}
        self._cleanup(key)

    def test_done_status_is_off(self):
        if _other_running():
            pytest.skip("Another running doc exists")
        key = f"TEST-T1-briefing-done-{uuid.uuid4().hex[:6]}"
        runs.insert_one({"key": key, "status": "done", "started_at": datetime.now(timezone.utc).isoformat(), "key_owner": "T1"})
        self.created.append(key)
        assert requests.get(f"{BASE_URL}/api/public/on-air").json()["on_air"] is False
        self._cleanup(key)

    def test_non_recording_key_is_off(self):
        if _other_running():
            pytest.skip("Another running doc exists")
        key = f"TEST-T1-price-alerts-{uuid.uuid4().hex[:6]}"
        self._insert(key, datetime.now(timezone.utc).isoformat())
        assert requests.get(f"{BASE_URL}/api/public/on-air").json()["on_air"] is False
        self._cleanup(key)
