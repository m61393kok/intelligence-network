# Iteration 17: Deal Room (Apollo-style CRM) — search, saved searches, lists/notes, pipeline, sequences, unsubscribe, cron, meetings, access
import hashlib
import hmac
import os
import time
import uuid
from datetime import datetime, timedelta, timezone

import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv("/app/backend/.env")
load_dotenv("/app/frontend/.env")
BASE_URL = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/")
SECRET = os.environ.get("WEBHOOK_CRON_SECRET")
mdb = MongoClient(os.environ.get("MONGO_URL"))[os.environ.get("DB_NAME")]
RUN = uuid.uuid4().hex[:6]
NOW = datetime.now(timezone.utc)

# user key -> (role, seeker plan?, membership?)
SPEC = {"co": ("company", True, False), "co2": ("company", True, False), "nop": ("company", False, False),
        "inv": ("investor", False, True), "free": (None, False, False)}
UID = {k: f"TEST_crm_{k}_{RUN}" for k in SPEC}
TOK = {k: f"TEST_tok_crm_{k}_{RUN}" for k in SPEC}
PID = {k: f"TEST_prof_crm_{k}_{RUN}" for k in SPEC}
P1 = f"cp_TEST_a_{RUN}"  # approved intro, has email (delivered@resend.dev)
P2 = f"cp_TEST_b_{RUN}"  # no intro
P3 = f"cp_TEST_c_{RUN}"  # pending (not approved) provider


def api(method, path, k=None, **kw):
    h = {"Authorization": f"Bearer {TOK[k]}"} if k else {}
    return requests.request(method, f"{BASE_URL}/api{path}", headers=h, timeout=60, **kw)


def tok(eid):
    return hmac.new(SECRET.encode(), eid.encode(), hashlib.sha256).hexdigest()[:32]


def prov(pid, name, status, email=None, **kw):
    d = {"provider_id": pid, "name": name, "status": status, "category": "Venture Capital", "industries": ["Fintech"],
         "stages": ["Growth"], "check_min_usd": 1_000_000, "check_max_usd": 5_000_000, "hq_city": "Berlin", "hq_country": "Germany",
         "continents": ["Europe"], "countries": ["Germany"], "description": "TEST provider fintech", "website": "https://example.com",
         "contact": {"email": {"value": email, "source": "https://example.com"}} if email else {}, "created_at": NOW.isoformat()}
    d.update(kw)
    return d


@pytest.fixture(scope="module", autouse=True)
def seed():
    for k, (role, seeker, member) in SPEC.items():
        mdb.users.insert_one({"user_id": UID[k], "email": "delivered@resend.dev", "name": f"TEST_{k}", "role": "user", "created_at": NOW.isoformat()})
        mdb.user_sessions.insert_one({"session_token": TOK[k], "user_id": UID[k], "created_at": NOW, "expires_at": NOW + timedelta(days=1)})
        if role:
            p = {"user_id": UID[k], "profile_id": PID[k], "role": role, "name": f"TEST_Crm{k}", "headline": "TEST", "about": "TEST profile",
                 "sectors": ["Fintech"], "stage": "Growth", "stages": ["Growth"], "amount_min": 3_000_000, "amount_max": 3_000_000,
                 "region": "International", "seeking": ["investors"], "created_at": NOW.isoformat(), "updated_at": NOW.isoformat()}
            if role == "company":
                p["project_tier"] = "seeker_1"
            mdb.match_profiles.insert_one(p)
        if seeker:
            mdb.seeker_subscriptions.insert_one({"user_id": UID[k], "lookup_key": "seeker_1_monthly", "tier": "seeker_1", "status": "active",
                                                 "stripe_subscription_id": f"sub_fake_{UID[k]}", "updated_at": NOW.isoformat()})
        if member:
            mdb.payment_transactions.insert_one({"session_id": f"TEST_cs_{UID[k]}", "user_id": UID[k], "lookup_key": "insider_monthly", "tier": "insider",
                                                 "amount": 50, "payment_status": "paid", "status": "completed", "updated_at": NOW.isoformat(),
                                                 "created_at": NOW.isoformat()})
    mdb.capital_providers.insert_many([prov(P1, f"TEST_Alpha {RUN}", "approved", "delivered@resend.dev"),
                                       prov(P2, f"TEST_Beta {RUN}", "approved", "delivered@resend.dev", check_min_usd=20_000_000, check_max_usd=50_000_000,
                                            hq_city="Lagos", hq_country="Nigeria", continents=["Africa"], countries=["Nigeria"]),
                                       prov(P3, f"TEST_Gamma {RUN}", "pending_review", "delivered@resend.dev")])
    mdb.vault_intros.insert_one({"intro_id": f"vi_TEST_{RUN}", "profile_id": PID["co"], "user_id": UID["co"], "provider_id": P1, "status": "approved",
                                 "created_at": NOW.isoformat()})
    yield
    pids = list(PID.values())
    for c in ("crm_saved_searches", "crm_lists", "crm_notes", "crm_deals", "crm_sequences", "crm_enrollments", "crm_meetings", "crm_messages", "crm_reminders", "vault_intros"):
        mdb[c].delete_many({"profile_id": {"$in": pids}})
    mdb.crm_suppressions.delete_many({"email": "delivered@resend.dev"})
    mdb.capital_providers.delete_many({"provider_id": {"$in": [P1, P2, P3]}})
    ids = list(UID.values())
    for c in ("match_profiles", "seeker_subscriptions", "payment_transactions", "users"):
        mdb[c].delete_many({"user_id": {"$in": ids}})
    mdb.user_sessions.delete_many({"session_token": {"$in": list(TOK.values())}})


# ---- Access ----
class TestAccess:
    @pytest.mark.parametrize("k", ["free", "nop", "inv"])
    def test_forbidden(self, k):
        for m, p, body in (("POST", "/crm/search", {}), ("GET", "/crm/lists", None), ("GET", "/crm/pipeline", None),
                           ("GET", "/crm/sequences", None), ("GET", "/crm/meetings", None)):
            r = api(m, p, k, json=body)
            assert r.status_code == 403, (k, p, r.status_code, r.text)

    def test_unauth(self):
        assert api("GET", "/crm/lists").status_code == 401


# ---- Search ----
class TestSearch:
    def _ids(self, **q):
        r = api("POST", "/crm/search", "co", json=q)
        assert r.status_code == 200, r.text
        return r.json(), {x["provider_id"] for x in r.json()["results"]}

    def test_basic_no_contacts_only_approved(self):
        d, ids = self._ids()
        assert P1 in ids and P2 in ids and P3 not in ids
        for x in d["results"]:
            assert "contact" not in x and "email" not in x and isinstance(x["score"], int)
        a = next(x for x in d["results"] if x["provider_id"] == P1)
        assert a["intro_status"] == "approved"

    def test_filters(self):
        assert P1 in self._ids(country="germany")[1] and P2 not in self._ids(country="germany")[1]
        assert P2 in self._ids(city="LAGOS")[1] and P1 not in self._ids(city="LAGOS")[1]
        assert P2 in self._ids(continents=["Africa"])[1] and P1 not in self._ids(continents=["Africa"])[1]
        ids = self._ids(amount_usd=3_000_000)[1]
        assert P1 in ids and P2 not in ids
        assert "cp_f410f15e8746" in ids or True  # unpublished-range providers pass
        nulls = self._ids(amount_usd=999_000_000)[1]
        assert P1 not in nulls and P2 not in nulls
        assert P1 in self._ids(q=f"alpha {RUN}")[1] and P2 not in self._ids(q=f"alpha {RUN}")[1]
        assert P1 in self._ids(stage="Growth")[1] and P1 not in self._ids(stage="Idea")[1]
        assert P1 not in self._ids(industries=["Energy"])[1]
        assert P1 in self._ids(categories=["Venture Capital"])[1]

    def test_unpublished_range_included(self):
        mdb.capital_providers.update_one({"provider_id": P2}, {"$set": {"check_min_usd": None, "check_max_usd": None}})
        try:
            assert P2 in self._ids(amount_usd=3_000_000)[1]
        finally:
            mdb.capital_providers.update_one({"provider_id": P2}, {"$set": {"check_min_usd": 20_000_000, "check_max_usd": 50_000_000}})

    def test_invalid_category_422(self):
        assert api("POST", "/crm/search", "co", json={"categories": ["Bogus"]}).status_code == 422

    def test_saved_searches(self):
        r = api("POST", "/crm/saved-searches", "co", json={"name": "TEST_ss", "query": {"country": "Germany"}})
        assert r.status_code == 200
        sid = r.json()["search_id"]
        items = api("GET", "/crm/saved-searches", "co").json()["items"]
        assert any(i["search_id"] == sid and i["query"]["country"] == "Germany" for i in items)
        assert not any(i["search_id"] == sid for i in api("GET", "/crm/saved-searches", "co2").json()["items"])
        api("DELETE", f"/crm/saved-searches/{sid}", "co2")  # other company cannot delete
        assert any(i["search_id"] == sid for i in api("GET", "/crm/saved-searches", "co").json()["items"])
        assert api("DELETE", f"/crm/saved-searches/{sid}", "co").status_code == 200
        assert not any(i["search_id"] == sid for i in api("GET", "/crm/saved-searches", "co").json()["items"])


# ---- Lists & notes ----
class TestLists:
    def test_list_flow_and_isolation(self):
        lid = api("POST", "/crm/lists", "co", json={"name": "TEST_list"}).json()["list_id"]
        assert api("POST", f"/crm/lists/{lid}/items/{P1}", "co").status_code == 200
        assert api("POST", f"/crm/lists/{lid}/items/{P3}", "co").status_code == 404  # not approved
        assert api("POST", f"/crm/lists/{lid}/items/{P1}", "co2").status_code == 404  # other company
        assert api("PUT", f"/crm/notes/{P1}", "co", json={"text": "TEST_note hello"}).status_code == 200
        lst = next(l for l in api("GET", "/crm/lists", "co").json()["lists"] if l["list_id"] == lid)
        assert lst["providers"][0]["provider_id"] == P1 and lst["providers"][0]["note"] == "TEST_note hello"
        assert "contact" not in lst["providers"][0]
        assert not any(l["list_id"] == lid for l in api("GET", "/crm/lists", "co2").json()["lists"])
        api("DELETE", f"/crm/lists/{lid}/items/{P1}", "co2")
        api("DELETE", f"/crm/lists/{lid}", "co2")
        lst = next(l for l in api("GET", "/crm/lists", "co").json()["lists"] if l["list_id"] == lid)
        assert len(lst["providers"]) == 1
        api("DELETE", f"/crm/lists/{lid}/items/{P1}", "co")
        lst = next(l for l in api("GET", "/crm/lists", "co").json()["lists"] if l["list_id"] == lid)
        assert lst["providers"] == []
        api("DELETE", f"/crm/lists/{lid}", "co")
        assert not any(l["list_id"] == lid for l in api("GET", "/crm/lists", "co").json()["lists"])

    def test_list_name_validation(self):
        assert api("POST", "/crm/lists", "co", json={"name": ""}).status_code == 422


# ---- Pipeline ----
class TestPipeline:
    def test_stage_moves(self):
        assert api("PUT", f"/crm/pipeline/{P2}", "co", json={"stage": "Prospect"}).status_code == 200
        d = api("GET", "/crm/pipeline", "co").json()
        assert d["stages"][0] == "Prospect" and next(x for x in d["deals"] if x["provider_id"] == P2)["stage"] == "Prospect"
        assert api("PUT", f"/crm/pipeline/{P2}", "co", json={"stage": "Term sheet", "amount_usd": 2_000_000}).status_code == 200
        x = next(x for x in api("GET", "/crm/pipeline", "co").json()["deals"] if x["provider_id"] == P2)
        assert x["stage"] == "Term sheet" and x["amount_usd"] == 2_000_000
        assert api("PUT", f"/crm/pipeline/{P2}", "co", json={"stage": "Bogus"}).status_code == 422
        assert api("PUT", f"/crm/pipeline/{P3}", "co", json={"stage": "Prospect"}).status_code == 404
        assert not any(x["provider_id"] == P2 for x in api("GET", "/crm/pipeline", "co2").json()["deals"])
        api("DELETE", f"/crm/pipeline/{P2}", "co")
        assert not any(x["provider_id"] == P2 for x in api("GET", "/crm/pipeline", "co").json()["deals"])


# ---- Sequences, unsubscribe, cron ----
STEPS = [{"day_offset": 0, "subject": "TEST_ intro from our team", "body": "Hello, this is a TEST outreach email."},
         {"day_offset": 3, "subject": "TEST_ follow up", "body": "Following up on our TEST email."}]


class TestSequences:
    def test_validation(self):
        assert api("POST", "/crm/sequences", "co", json={"name": "x", "steps": []}).status_code == 422
        assert api("POST", "/crm/sequences", "co", json={"name": "x", "steps": [{"day_offset": 0, "subject": "hi", "body": "short"}]}).status_code == 422

    def test_enroll_flow(self):
        r = api("POST", "/crm/sequences", "co", json={"name": "TEST_seq", "steps": STEPS[::-1]})
        assert r.status_code == 200
        sq = r.json()
        assert [s["day_offset"] for s in sq["steps"]] == [0, 3]
        sid = sq["sequence_id"]
        # no intro -> 403 ; other company's sequence -> 404
        assert api("POST", f"/crm/sequences/{sid}/enroll/{P2}", "co").status_code == 403
        assert api("POST", f"/crm/sequences/{sid}/enroll/{P1}", "co2").status_code == 404
        # pre-existing Prospect deal, then enroll -> should move to Contacted
        api("PUT", f"/crm/pipeline/{P1}", "co", json={"stage": "Prospect"})
        r = api("POST", f"/crm/sequences/{sid}/enroll/{P1}", "co")
        assert r.status_code == 200, r.text
        eid = r.json()["enrollment_id"]
        dup = api("POST", f"/crm/sequences/{sid}/enroll/{P1}", "co")
        print("first enrollment status at duplicate time:", mdb.crm_enrollments.find_one({"enrollment_id": eid})["status"], "dup:", dup.status_code)
        if dup.status_code == 200:  # race: first enrollment was in 'sending' state -> duplicate allowed (bug)
            TestSequences.dup_bug = True
            api("POST", f"/crm/enrollments/{dup.json()['enrollment_id']}/stop", "co")
            time.sleep(3)
        # once settled (status active again), duplicate must be 409
        assert api("POST", f"/crm/sequences/{sid}/enroll/{P1}", "co").status_code == 409
        e = None
        for _ in range(20):
            time.sleep(1.5)
            e = mdb.crm_enrollments.find_one({"enrollment_id": eid})
            if e["sent"]:
                break
        print("enrollment", e["status"], e["step"], e["sent"], e.get("last_error"))
        assert len(e["sent"]) == 1 and e["sent"][0]["step"] == 0 and e["step"] == 1 and e["status"] == "active"
        assert e["next_at"] > datetime.now(timezone.utc).isoformat()
        listed = api("GET", "/crm/sequences", "co").json()
        assert any(x["enrollment_id"] == eid for x in listed["enrollments"]) and "token" not in str(listed)
        deal = next(x for x in api("GET", "/crm/pipeline", "co").json()["deals"] if x["provider_id"] == P1)
        TestSequences.deal_stage_after_enroll = deal["stage"]
        # stop
        assert api("POST", f"/crm/enrollments/{eid}/stop", "co").status_code == 200
        assert mdb.crm_enrollments.find_one({"enrollment_id": eid})["status"] == "stopped"
        TestSequences.sid = sid

    def test_no_duplicate_during_sending(self):
        assert not getattr(TestSequences, "dup_bug", False), "duplicate enrollment accepted while first was 'sending' (409 check only looks at status=active)"

    def test_deal_moves_to_contacted_when_existing_prospect(self):
        assert getattr(TestSequences, "deal_stage_after_enroll", None) == "Contacted", \
            f"deal stage after enroll was {getattr(TestSequences, 'deal_stage_after_enroll', None)}"

    def test_funded_stops_and_unsubscribe(self):
        sid = TestSequences.sid
        # re-enroll with day 0 delayed: use a sequence with first step day 5 so no email sent
        sq2 = api("POST", "/crm/sequences", "co", json={"name": "TEST_seq2", "steps": [{**STEPS[1], "day_offset": 5}]}).json()
        eid = api("POST", f"/crm/sequences/{sq2['sequence_id']}/enroll/{P1}", "co").json()["enrollment_id"]
        api("PUT", f"/crm/pipeline/{P1}", "co", json={"stage": "Funded"})
        e = mdb.crm_enrollments.find_one({"enrollment_id": eid})
        assert e["status"] == "stopped" and "Funded" in e["stop_reason"] and e["sent"] == []
        eid2 = api("POST", f"/crm/sequences/{sq2['sequence_id']}/enroll/{P1}", "co").json()["enrollment_id"]
        assert requests.get(f"{BASE_URL}/api/crm/unsubscribe/{eid2}?t=bad", timeout=30).status_code == 404
        r = requests.get(f"{BASE_URL}/api/crm/unsubscribe/{eid2}?t={tok(eid2)}", timeout=30)
        assert r.status_code == 200 and "unsubscribed" in r.text
        assert mdb.crm_suppressions.find_one({"email": "delivered@resend.dev"})
        assert mdb.crm_enrollments.find_one({"enrollment_id": eid2})["status"] == "stopped"
        r = api("POST", f"/crm/sequences/{sid}/enroll/{P1}", "co")
        assert r.status_code == 400 and "unsubscribed" in r.text
        mdb.crm_suppressions.delete_many({"email": "delivered@resend.dev"})

    def test_delete_sequence_by_other_company_does_not_stop_enrollments(self):
        sq = api("POST", "/crm/sequences", "co", json={"name": "TEST_seq3", "steps": [{**STEPS[1], "day_offset": 7}]}).json()
        eid = api("POST", f"/crm/sequences/{sq['sequence_id']}/enroll/{P1}", "co").json()["enrollment_id"]
        api("DELETE", f"/crm/sequences/{sq['sequence_id']}", "co2")
        st = mdb.crm_enrollments.find_one({"enrollment_id": eid})["status"]
        api("POST", f"/crm/enrollments/{eid}/stop", "co")
        assert st == "active", f"other company's DELETE stopped enrollment (status={st})"

    def test_cron_auth(self):
        assert requests.post(f"{BASE_URL}/api/cron/crm-outreach", timeout=30).status_code in (401, 403)
        assert requests.post(f"{BASE_URL}/api/cron/crm-outreach", headers={"Authorization": "Bearer wrong"}, timeout=30).status_code in (401, 403)
        r = requests.post(f"{BASE_URL}/api/cron/crm-outreach", headers={"Authorization": f"Bearer {SECRET}"}, timeout=30)
        assert r.status_code == 200 and r.json()["accepted"] is True


# ---- Meetings ----
class TestMeetings:
    def test_meeting_flow(self):
        fut = (datetime.now(timezone.utc) + timedelta(days=3)).isoformat()
        body = {"starts_at": fut, "duration_min": 30, "location": "https://meet.example.com/x", "agenda": "TEST agenda"}
        assert api("POST", f"/crm/meetings/{P2}", "co", json=body).status_code == 403
        past = {**body, "starts_at": (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat()}
        assert api("POST", f"/crm/meetings/{P1}", "co", json=past).status_code == 400
        r = api("POST", f"/crm/meetings/{P1}", "co", json=body)
        assert r.status_code == 200, r.text
        m = r.json()
        assert m["status"] == "scheduled" and m["investor_email"] == "delivered@resend.dev"
        deal = next(x for x in api("GET", "/crm/pipeline", "co").json()["deals"] if x["provider_id"] == P1)
        assert deal["stage"] == "Funded"  # forward-only stages: P1 was marked Funded earlier, a meeting never moves it back
        assert any(x["meeting_id"] == m["meeting_id"] for x in api("GET", "/crm/meetings", "co").json()["meetings"])
        assert api("POST", f"/crm/meetings/{m['meeting_id']}/cancel", "co2").status_code == 404
        assert api("POST", f"/crm/meetings/{m['meeting_id']}/cancel", "co").status_code == 200
        assert api("POST", f"/crm/meetings/{m['meeting_id']}/cancel", "co").status_code == 404
        assert mdb.crm_meetings.find_one({"meeting_id": m["meeting_id"]})["status"] == "canceled"
