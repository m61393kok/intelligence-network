# Buyer Finder: Deal Room Buyers pipeline + Gmail reply tracking (iteration_26)
import os
import pytest
import requests
from dotenv import dotenv_values
from pymongo import MongoClient

BASE_URL = os.environ.get('REACT_APP_BACKEND_URL') or dotenv_values('/app/frontend/.env')['REACT_APP_BACKEND_URL']
BASE_URL = BASE_URL.rstrip('/')
ADMIN = {"Authorization": "Bearer test_admin_token"}
NONADMIN = {"Authorization": "Bearer test_pay_token"}
_v = dotenv_values('/app/backend/.env')
db = MongoClient(_v['MONGO_URL'])[_v['DB_NAME']]

BREAK = {"intent": 20, "fit": 10, "urgency": 5, "authority": 5, "recency": 10}


def _lead(lead_id, **kw):
    d = {"lead_id": lead_id, "profile_id": "bfp_3cd33457c7", "status": "new", "found_at": "2026-12-01T00:00:00+00:00",
         "score": 50, "tier": "potential", "platform": "web", "post_url": "https://example.com", "title": "TEST lead",
         "requested": "TEST chatbot", "breakdown": BREAK, "evidence": "TEST", "evidence_verified": True,
         "follow_up_status": "none", "notes": "", "company": f"TEST_{lead_id}"}
    d.update(kw)
    return d


@pytest.fixture(scope="module", autouse=True)
def seed():
    ids = ["lead_TEST_x", "lead_TEST_dr1", "lead_TEST_dr2"]
    db.bf_leads.delete_many({"lead_id": {"$in": ids}})
    db.bf_replies.delete_many({"lead_id": {"$in": ids}})
    prev_sync = db.site_settings.find_one({"name": "bf_mail_sync"})
    db.site_settings.delete_one({"name": "bf_mail_sync"})
    db.bf_leads.insert_one(_lead("lead_TEST_x", status="contacted", contact_email="no-reply@accounts.google.com"))
    db.bf_leads.insert_one(_lead("lead_TEST_dr1", value_usd=1000))
    db.bf_leads.insert_one(_lead("lead_TEST_dr2", value_usd=2500, follow_up_status="scheduled", follow_up_at="2026-01-01T00:00:00+00:00"))
    yield
    db.bf_leads.delete_many({"lead_id": {"$in": ids}})
    db.bf_replies.delete_many({"lead_id": {"$in": ids}})
    db.site_settings.delete_one({"name": "bf_mail_sync"})
    if prev_sync:
        db.site_settings.insert_one(prev_sync)


def board():
    r = requests.get(f"{BASE_URL}/api/buyer-finder/deal-room", headers=ADMIN, timeout=30)
    assert r.status_code == 200
    return r.json()


# Deal Room: add / remove / auth
class TestDealRoom:
    def test_add_and_board(self):
        before = board()
        for lid in ("lead_TEST_dr1", "lead_TEST_dr2"):
            r = requests.post(f"{BASE_URL}/api/buyer-finder/leads/{lid}/deal-room", headers=ADMIN, timeout=30)
            assert r.status_code == 200 and r.json()["ok"] is True
        d = board()
        assert d["stages"] == ["new", "contacted", "replied", "meeting", "proposal", "won", "lost"]
        ids = {l["lead_id"]: l for l in d["leads"]}
        assert "lead_TEST_dr1" in ids and "lead_TEST_dr2" in ids
        assert ids["lead_TEST_dr2"]["follow_up_due"] is True
        assert ids["lead_TEST_dr1"]["follow_up_due"] is False
        assert ids["lead_TEST_dr1"]["unread_replies"] == 0
        assert d["totals"]["new"]["count"] == before["totals"]["new"]["count"] + 2
        assert d["totals"]["new"]["value"] == before["totals"]["new"]["value"] + 3500
        assert "outreach" not in ids["lead_TEST_dr1"] and "keys" not in ids["lead_TEST_dr1"]
        lead = requests.get(f"{BASE_URL}/api/buyer-finder/leads/lead_TEST_dr1", headers=ADMIN, timeout=30).json()
        assert lead.get("deal_room", {}).get("added_by") == "m61393@gmail.com"

    def test_move_stage_updates_totals(self):
        before = board()
        r = requests.patch(f"{BASE_URL}/api/buyer-finder/leads/lead_TEST_dr1", headers=ADMIN, json={"status": "meeting"}, timeout=30)
        assert r.status_code == 200
        d = board()
        assert d["totals"]["meeting"]["count"] == before["totals"]["meeting"]["count"] + 1
        assert d["totals"]["meeting"]["value"] == before["totals"]["meeting"]["value"] + 1000
        assert d["totals"]["new"]["count"] == before["totals"]["new"]["count"] - 1

    def test_invalid_stage_rejected(self):
        r = requests.patch(f"{BASE_URL}/api/buyer-finder/leads/lead_TEST_dr1", headers=ADMIN, json={"status": "bogus"}, timeout=30)
        assert r.status_code == 422

    def test_unknown_lead_404(self):
        r = requests.post(f"{BASE_URL}/api/buyer-finder/leads/lead_nope_zzz/deal-room", headers=ADMIN, timeout=30)
        assert r.status_code == 404

    def test_non_admin_403(self):
        for m, p in (("post", "/leads/lead_TEST_dr1/deal-room"), ("delete", "/leads/lead_TEST_dr1/deal-room"), ("get", "/deal-room"),
                     ("get", "/mailbox"), ("post", "/mailbox/sync"), ("get", "/leads/lead_TEST_x/replies")):
            r = requests.request(m, f"{BASE_URL}/api/buyer-finder{p}", headers=NONADMIN, timeout=30)
            assert r.status_code == 403, (m, p, r.status_code)
            r = requests.request(m, f"{BASE_URL}/api/buyer-finder{p}", timeout=30)
            assert r.status_code == 401, (m, p, r.status_code)

    def test_remove(self):
        r = requests.delete(f"{BASE_URL}/api/buyer-finder/leads/lead_TEST_dr2/deal-room", headers=ADMIN, timeout=30)
        assert r.status_code == 200
        assert "lead_TEST_dr2" not in {l["lead_id"] for l in board()["leads"]}
        assert "deal_room" not in db.bf_leads.find_one({"lead_id": "lead_TEST_dr2"})


# Mailbox: status, sync, dedupe, reply matching
class TestMailbox:
    def test_status(self):
        r = requests.get(f"{BASE_URL}/api/buyer-finder/mailbox", headers=ADMIN, timeout=30)
        assert r.status_code == 200
        d = r.json()
        assert d["connected"] == ["gmail"]
        assert "last_sync_at" in d and isinstance(d["last_errors"], dict)

    def test_sync_matches_and_dedupes(self):
        r = requests.post(f"{BASE_URL}/api/buyer-finder/mailbox/sync", headers=ADMIN, timeout=240)
        assert r.status_code == 200, r.text
        d = r.json()
        print("sync1", {k: d.get(k) for k in ("checked", "new", "errors")})
        assert d["checked"] == ["gmail"]
        assert d["errors"] == {}
        assert d["new"] >= 1
        lead = db.bf_leads.find_one({"lead_id": "lead_TEST_x"})
        assert lead["status"] == "replied"
        n = db.bf_replies.count_documents({"lead_id": "lead_TEST_x"})
        assert lead["reply_count"] == n
        r2 = requests.post(f"{BASE_URL}/api/buyer-finder/mailbox/sync", headers=ADMIN, timeout=240)
        assert r2.status_code == 200
        assert r2.json()["new"] == 0
        assert db.bf_replies.count_documents({"lead_id": "lead_TEST_x"}) == n
        assert db.bf_leads.find_one({"lead_id": "lead_TEST_x"})["reply_count"] == n
        st = requests.get(f"{BASE_URL}/api/buyer-finder/mailbox", headers=ADMIN, timeout=30).json()
        assert st["last_sync_at"]

    def test_replies_and_mark_read(self):
        # add to deal room to observe unread count
        requests.post(f"{BASE_URL}/api/buyer-finder/leads/lead_TEST_x/deal-room", headers=ADMIN, timeout=30)
        x = next(l for l in board()["leads"] if l["lead_id"] == "lead_TEST_x")
        assert x["unread_replies"] >= 1
        r = requests.get(f"{BASE_URL}/api/buyer-finder/leads/lead_TEST_x/replies", headers=ADMIN, timeout=30)
        assert r.status_code == 200
        reps = r.json()["replies"]
        assert len(reps) >= 1
        rep = reps[0]
        assert rep["provider"] == "gmail" and rep["from"] == "no-reply@accounts.google.com"
        assert "_id" not in rep
        print("summary:", rep.get("summary"), rep.get("sentiment"))
        assert rep.get("summary")
        assert db.bf_replies.count_documents({"lead_id": "lead_TEST_x", "read": False}) == 0
        x = next(l for l in board()["leads"] if l["lead_id"] == "lead_TEST_x")
        assert x["unread_replies"] == 0
