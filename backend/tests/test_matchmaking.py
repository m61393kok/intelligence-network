# Iteration 13: Matchmaking (profiles, AI suggestions, mutual-yes matches, podcast features, slots) + public Showcase
import os
import time
import uuid
from datetime import datetime, timezone, timedelta

import pytest
import requests
from pymongo import MongoClient

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/")
mdb = MongoClient(os.environ.get("MONGO_URL", "mongodb://localhost:27017"))["test_database"]
RUN = uuid.uuid4().hex[:6]
LEDGERLINE = "15d8aaa9-e204-4886-973f-26a9303f5bed"
HARBOR = "1ae2e950-c3b6-4b5a-bb15-6f4c575c4e27"

USERS = {k: f"t1-{k}-{RUN}" for k in ("inv", "cust", "co", "co2", "out")}
TOK = {k: f"TEST_tok_{k}_{RUN}" for k in USERS}
STATE = {}


def h(token):
    return {"Authorization": f"Bearer {token}"}


def api(method, path, token=None, **kw):
    return requests.request(method, f"{BASE_URL}/api{path}", headers=h(token) if token else {}, timeout=120, **kw)


PROFILES = {
    "inv": dict(role="investor", name=f"TEST_Inv {RUN}", headline="Seed capital for fintech", about="We write seed and growth checks into fintech software.",
                sectors=["Fintech"], stages=["Growth", "Early revenue"], amount_min=1_000_000, amount_max=10_000_000, region="Northeast"),
    "cust": dict(role="customer", name=f"TEST_Cust {RUN}", headline="Retail chain buying software", about="We buy bookkeeping and AI software for 200 stores.",
                 sectors=["Fintech", "Consumer"], stages=["Growth"], amount_min=50_000, amount_max=500_000, region="Northeast"),
    "co": dict(role="company", name=f"TEST_Co {RUN}", headline="Payments infra for SMBs", about="We run payment rails for small businesses in the US.",
               sectors=["Fintech"], stage="Growth", amount_min=3_000_000, amount_max=3_000_000, region="Northeast", seeking=["investors"]),
    "co2": dict(role="company", name=f"TEST_Co2 {RUN}", headline="Inventory AI for retail", about="Inventory forecasting AI for consumer retail chains.",
                sectors=["Consumer", "Fintech"], stage="Early revenue", amount_min=2_000_000, amount_max=2_000_000, region="Northeast",
                seeking=["customers", "investors", "listeners"]),
}


@pytest.fixture(scope="module", autouse=True)
def seed_users():
    now = datetime.now(timezone.utc)
    for k, uid in USERS.items():
        mdb.users.insert_one({"user_id": uid, "email": f"{uid}@example.com", "name": f"TEST {k}", "role": "user", "created_at": now.isoformat()})
        mdb.user_sessions.insert_one({"session_token": TOK[k], "user_id": uid, "session_id": f"TEST_{uid}",
                                      "created_at": now.isoformat(), "expires_at": (now + timedelta(days=1)).isoformat()})
        mdb.payment_transactions.insert_one({"session_id": f"TEST_cs_{uid}", "user_id": uid, "lookup_key": "insider_monthly", "tier": "insider",
                                             "amount": 19, "payment_status": "paid", "status": "completed", "updated_at": now.isoformat(),
                                             "created_at": now.isoformat()})
    yield
    pids = [p["profile_id"] for p in mdb.match_profiles.find({"user_id": {"$in": list(USERS.values())}}, {"profile_id": 1})]
    mids = [m["match_id"] for m in mdb.matches.find({"profile_ids": {"$in": pids}}, {"match_id": 1})] if pids else []
    eps = [m.get("episode_id") for m in mdb.matches.find({"match_id": {"$in": mids}}) if m.get("episode_id")]
    print(f"\nCLEANUP profiles={pids} matches={mids} episodes={eps}")
    for e in eps:
        mdb.episodes.delete_one({"episode_id": e})
    mdb.episodes.delete_many({"match_id": {"$in": mids}}) if mids else None
    mdb.automation_runs.delete_many({"key": {"$in": [f"showcase-{m}" for m in mids]}}) if mids else None
    mdb.matches.delete_many({"match_id": {"$in": mids}}) if mids else None
    if pids:
        mdb.match_likes.delete_many({"$or": [{"from_profile": {"$in": pids}}, {"to_profile": {"$in": pids}}]})
        mdb.match_scores.delete_many({"key": {"$regex": "|".join(pids)}})
        mdb.showcase_interest.delete_many({"profile_id": {"$in": pids}})
    mdb.showcase_interest.delete_many({"user_id": {"$in": list(USERS.values())}})
    mdb.match_profiles.delete_many({"user_id": {"$in": list(USERS.values())}})
    mdb.users.delete_many({"user_id": {"$in": list(USERS.values())}})
    mdb.user_sessions.delete_many({"session_token": {"$in": list(TOK.values())}})
    mdb.payment_transactions.delete_many({"session_id": {"$in": [f"TEST_cs_{u}" for u in USERS.values()]}})


# ---- Access control ----
class TestAccess:
    def test_options_public(self):
        d = api("GET", "/match/options").json()
        assert "Fintech" in d["sectors"] and d["stages"] and d["regions"]

    def test_me(self):
        assert api("GET", "/match/me").status_code == 401
        assert api("GET", "/match/me", "test_free_token").json()["has_access"] is False
        d = api("GET", "/match/me", "test_pay_token").json()
        assert d["has_access"] is True and d["profile"]["name"] == "Ledgerline" and "user_id" not in d["profile"]
        assert api("GET", "/match/me", "test_admin_token").json()["is_admin"] is True
        assert api("GET", "/match/me", TOK["inv"]).json()["has_access"] is True

    @pytest.mark.parametrize("method,path", [("PUT", "/match/profile"), ("GET", "/match/suggestions"), ("GET", "/match/matches"),
                                             ("GET", "/match/slots"), ("POST", "/match/decide")])
    def test_free_403_unauth_401(self, method, path):
        body = PROFILES["inv"] if path == "/match/profile" else ({"profile_id": LEDGERLINE, "decision": "yes"} if path == "/match/decide" else None)
        assert api(method, path, "test_free_token", json=body).status_code == 403
        assert api(method, path, json=body).status_code == 401

    def test_admin_endpoints_non_admin(self):
        assert api("GET", "/match/admin/features", "test_pay_token").status_code == 403


# ---- Profile validation & upsert ----
class TestProfile:
    def test_create_profiles(self):
        for k, p in PROFILES.items():
            r = api("PUT", "/match/profile", TOK[k], json=p)
            assert r.status_code == 200, r.text
            d = r.json()
            assert d["name"] == p["name"] and "user_id" not in d and "_id" not in d
            STATE[k] = d["profile_id"]
        assert api("GET", "/match/profile".replace("profile", "me"), TOK["co"]).json()["profile"]["seeking"] == ["investors"]

    def test_role_normalisation(self):
        inv = api("GET", "/match/me", TOK["inv"]).json()["profile"]
        assert inv["stage"] is None and inv["seeking"] == []
        co = api("GET", "/match/me", TOK["co"]).json()["profile"]
        assert co["stages"] == []

    def test_company_requires_stage(self):
        p = {**PROFILES["co"], "stage": None}
        assert api("PUT", "/match/profile", TOK["out"], json=p).status_code == 400

    def test_min_gt_max(self):
        p = {**PROFILES["inv"], "amount_min": 9, "amount_max": 5}
        assert api("PUT", "/match/profile", TOK["out"], json=p).status_code == 400

    def test_invalid_sector_422(self):
        assert api("PUT", "/match/profile", TOK["out"], json={**PROFILES["inv"], "sectors": ["Bogus"]}).status_code == 422
        assert api("PUT", "/match/profile", TOK["out"], json={**PROFILES["inv"], "region": "Mars"}).status_code == 422
        assert api("PUT", "/match/profile", TOK["out"], json={**PROFILES["inv"], "about": "short"}).status_code == 422

    def test_upsert_keeps_id(self):
        r = api("PUT", "/match/profile", TOK["inv"], json={**PROFILES["inv"], "headline": "Updated seed capital for fintech"})
        assert r.status_code == 200 and r.json()["profile_id"] == STATE["inv"]
        assert r.json()["headline"] == "Updated seed capital for fintech"
        assert mdb.match_profiles.count_documents({"user_id": USERS["inv"]}) == 1

    def test_suggestions_without_profile_400(self):
        assert api("GET", "/match/suggestions", TOK["out"]).status_code == 400


# ---- Suggestions (complementary roles) ----
class TestSuggestions:
    def ids(self, k, token=None):
        r = api("GET", "/match/suggestions", token or TOK[k])
        assert r.status_code == 200, r.text
        s = r.json()["suggestions"]
        for c in s:
            assert 0 <= c["score"] <= 100 and isinstance(c["reason"], str) and c["reason"]
            assert "user_id" not in c and "email" not in c and "_id" not in c
        STATE[f"sugg_{k}"] = s
        return {c["profile_id"]: c for c in s}

    def test_investor_sees_companies_seeking_investors(self):
        ids = self.ids("inv")
        assert {STATE["co"], STATE["co2"], LEDGERLINE} <= set(ids)
        assert all(c["role"] == "company" for c in ids.values())
        assert STATE["inv"] not in ids

    def test_customer_sees_companies_seeking_customers(self):
        ids = self.ids("cust")
        assert STATE["co2"] in ids and LEDGERLINE in ids
        assert STATE["co"] not in ids  # co seeks investors only
        assert all(c["role"] == "company" for c in ids.values())

    def test_company_sees_only_sought_roles(self):
        ids = self.ids("co")
        assert STATE["inv"] in ids and HARBOR in ids
        assert all(c["role"] == "investor" for c in ids.values())
        ids2 = self.ids("co2")
        assert STATE["inv"] in ids2 and STATE["cust"] in ids2

    def test_pay_user_excludes_decided(self):
        ids = self.ids("pay", "test_pay_token")
        assert HARBOR not in ids
        assert STATE["inv"] in ids and STATE["cust"] in ids


# ---- Decide & mutual match ----
class TestDecide:
    def test_one_sided_yes_no_match(self):
        r = api("POST", "/match/decide", TOK["co"], json={"profile_id": STATE["inv"], "decision": "yes"})
        assert r.status_code == 200 and r.json()["matched"] is False
        s = {c["profile_id"]: c for c in api("GET", "/match/suggestions", TOK["inv"]).json()["suggestions"]}
        assert s[STATE["co"]]["likes_you"] is True
        assert STATE["inv"] not in {c["profile_id"] for c in api("GET", "/match/suggestions", TOK["co"]).json()["suggestions"]}

    def test_mutual_yes_creates_match_once(self):
        r = api("POST", "/match/decide", TOK["inv"], json={"profile_id": STATE["co"], "decision": "yes"})
        assert r.status_code == 200 and r.json()["matched"] is True
        STATE["m1"] = r.json()["match_id"]
        r2 = api("POST", "/match/decide", TOK["inv"], json={"profile_id": STATE["co"], "decision": "yes"})
        assert r2.json()["match_id"] == STATE["m1"]
        r3 = api("POST", "/match/decide", TOK["co"], json={"profile_id": STATE["inv"], "decision": "yes"})
        assert r3.json()["match_id"] == STATE["m1"]
        assert mdb.matches.count_documents({"profile_ids": sorted([STATE["co"], STATE["inv"]])}) == 1

    def test_no_decision_excluded(self):
        r = api("POST", "/match/decide", TOK["inv"], json={"profile_id": LEDGERLINE, "decision": "no"})
        assert r.json()["matched"] is False
        assert LEDGERLINE not in {c["profile_id"] for c in api("GET", "/match/suggestions", TOK["inv"]).json()["suggestions"]}

    def test_decide_invalid(self):
        assert api("POST", "/match/decide", TOK["inv"], json={"profile_id": STATE["cust"], "decision": "yes"}).status_code == 404  # same-side
        assert api("POST", "/match/decide", TOK["inv"], json={"profile_id": STATE["inv"], "decision": "yes"}).status_code == 404  # self
        assert api("POST", "/match/decide", TOK["inv"], json={"profile_id": "nope", "decision": "yes"}).status_code == 404
        assert api("POST", "/match/decide", TOK["inv"], json={"profile_id": STATE["co"], "decision": "maybe"}).status_code == 422

    def test_second_match_customer(self):
        assert api("POST", "/match/decide", TOK["cust"], json={"profile_id": STATE["co2"], "decision": "yes"}).json()["matched"] is False
        r = api("POST", "/match/decide", TOK["co2"], json={"profile_id": STATE["cust"], "decision": "yes"})
        assert r.json()["matched"] is True
        STATE["m2"] = r.json()["match_id"]
        api("POST", "/match/decide", TOK["co2"], json={"profile_id": STATE["inv"], "decision": "yes"})
        r = api("POST", "/match/decide", TOK["inv"], json={"profile_id": STATE["co2"], "decision": "yes"})
        assert r.json()["matched"] is True
        STATE["m3"] = r.json()["match_id"]

    def test_matches_list_view(self):
        ms = {m["match_id"]: m for m in api("GET", "/match/matches", TOK["inv"]).json()["matches"]}
        m = ms[STATE["m1"]]
        assert m["status"] == "matched" and m["kind"] == "company-investor"
        assert m["company"]["name"] == PROFILES["co"]["name"] and m["partner"]["profile_id"] == STATE["inv"]
        assert m["contact_email"] == f"{USERS['co']}@example.com"
        assert "user_id" not in m["company"] and "user_ids" not in m
        m2 = {x["match_id"]: x for x in api("GET", "/match/matches", TOK["cust"]).json()["matches"]}[STATE["m2"]]
        assert m2["kind"] == "company-customer"


# ---- Feature requests, admin queue, live booking ----
class TestFeatureLive:
    def test_non_participant_404(self):
        assert api("POST", f"/match/matches/{STATE['m1']}/feature", TOK["cust"], json={"format": "live"}).status_code == 404
        assert api("POST", f"/match/matches/{STATE['m1']}/feature", TOK["inv"], json={"format": "tv"}).status_code == 422

    def test_request_live_and_admin_list(self):
        r = api("POST", f"/match/matches/{STATE['m1']}/feature", TOK["co"], json={"format": "live", "note": "TEST  note"})
        assert r.status_code == 200
        assert api("POST", f"/match/matches/{STATE['m1']}/feature", TOK["inv"], json={"format": "ai"}).status_code == 400
        q = {m["match_id"]: m for m in api("GET", "/match/admin/features", "test_admin_token").json()["matches"]}
        assert q[STATE["m1"]]["status"] == "feature_requested" and q[STATE["m1"]]["format"] == "live" and q[STATE["m1"]]["note"] == "TEST note"
        assert "contact_email" not in q[STATE["m1"]]

    def test_book_before_approval_400(self):
        slot = api("GET", "/match/slots", TOK["co"]).json()["slots"][0]
        assert api("POST", f"/match/matches/{STATE['m1']}/book", TOK["co"], json={"slot": slot}).status_code == 400

    def test_non_admin_approve_403(self):
        assert api("POST", f"/match/admin/features/{STATE['m1']}/approve", TOK["co"]).status_code == 403
        assert api("POST", f"/match/admin/features/{STATE['m1']}/decline", TOK["co"]).status_code == 403

    def test_approve_live_and_book(self):
        r = api("POST", f"/match/admin/features/{STATE['m1']}/approve", "test_admin_token")
        assert r.status_code == 200 and r.json()["status"] == "approved"
        slots = api("GET", "/match/slots", TOK["co"]).json()["slots"]
        assert slots and all(datetime.fromisoformat(s).hour in (13, 15) for s in slots)
        assert api("POST", f"/match/matches/{STATE['m1']}/book", TOK["co"], json={"slot": "2020-01-01T13:00:00-05:00"}).status_code == 400
        STATE["slot"] = slots[-1]
        r = api("POST", f"/match/matches/{STATE['m1']}/book", TOK["inv"], json={"slot": STATE["slot"]})
        assert r.status_code == 200 and r.json()["slot"] == STATE["slot"]
        m = {x["match_id"]: x for x in api("GET", "/match/matches", TOK["co"]).json()["matches"]}[STATE["m1"]]
        assert m["status"] == "booked" and m["slot"] == STATE["slot"]
        assert STATE["slot"] not in api("GET", "/match/slots", TOK["co"]).json()["slots"]

    def test_decline_then_rerequest_and_409(self):
        assert api("POST", f"/match/matches/{STATE['m2']}/feature", TOK["cust"], json={"format": "live"}).status_code == 200
        assert api("POST", f"/match/admin/features/{STATE['m2']}/decline", "test_admin_token").status_code == 200
        m = {x["match_id"]: x for x in api("GET", "/match/matches", TOK["cust"]).json()["matches"]}[STATE["m2"]]
        assert m["status"] == "declined"
        assert api("POST", f"/match/admin/features/{STATE['m2']}/decline", "test_admin_token").status_code == 404
        assert api("POST", f"/match/matches/{STATE['m2']}/feature", TOK["co2"], json={"format": "live"}).status_code == 200
        assert api("POST", f"/match/admin/features/{STATE['m2']}/approve", "test_admin_token").json()["status"] == "approved"
        r = api("POST", f"/match/matches/{STATE['m2']}/book", TOK["cust"], json={"slot": STATE["slot"]})
        assert r.status_code == 409


# ---- Public showcase & listener interest ----
class TestShowcase:
    def test_lists_only_listener_companies(self):
        d = api("GET", "/public/showcase").json()
        ids = {c["profile_id"]: c for c in d["companies"]}
        assert STATE["co2"] in ids and LEDGERLINE in ids and STATE["co"] not in ids
        for c in d["companies"]:
            assert c["role"] == "company" and "listeners" in c["seeking"]
            assert "user_id" not in c and "email" not in c and "_id" not in c and isinstance(c["interest"], int)

    def test_sector_filter(self):
        ids = {c["profile_id"] for c in api("GET", "/public/showcase?sector=Consumer").json()["companies"]}
        assert STATE["co2"] in ids and LEDGERLINE not in ids
        assert len(api("GET", "/public/showcase?sector=Bogus").json()["companies"]) >= 2

    def test_toggle_interest(self):
        assert api("POST", f"/showcase/{STATE['co2']}/interest").status_code == 401
        r = api("POST", f"/showcase/{STATE['co2']}/interest", "test_free_token")
        assert r.status_code == 200 and r.json()["interested"] is True and r.json()["interest"] == 1
        assert STATE["co2"] in api("GET", "/showcase/mine", "test_free_token").json()["profile_ids"]
        assert api("GET", "/match/me", TOK["co2"]).json()["listener_interest"] == 1
        r = api("POST", f"/showcase/{STATE['co2']}/interest", "test_free_token")
        assert r.json()["interested"] is False and r.json()["interest"] == 0

    def test_interest_own_or_non_listing_404(self):
        assert api("POST", f"/showcase/{STATE['co2']}/interest", TOK["co2"]).status_code == 404
        assert api("POST", f"/showcase/{STATE['co']}/interest", "test_free_token").status_code == 404
        assert api("POST", f"/showcase/{STATE['inv']}/interest", "test_free_token").status_code == 404


# ---- AI showcase episode (LLM + ElevenLabs, slow) ----
class TestAIShowcase:
    def test_ai_episode_flow(self):
        m3 = STATE["m3"]
        assert api("POST", f"/match/matches/{m3}/feature", TOK["inv"], json={"format": "ai"}).status_code == 200
        r = api("POST", f"/match/admin/features/{m3}/approve", "test_admin_token")
        assert r.status_code == 200 and r.json()["status"] == "producing"
        seen_on_air = None
        status, m = None, None
        deadline = time.time() + 420
        slow = []
        while time.time() < deadline:
            time.sleep(5)
            t0 = time.time()
            try:
                oa = api("GET", "/public/on-air").json()
                if oa.get("on_air"):
                    seen_on_air = oa
                m = {x["match_id"]: x for x in api("GET", "/match/matches", TOK["inv"]).json()["matches"]}[m3]
            except Exception as e:  # API may stall while TTS runs
                print(f"poll error: {e}")
                continue
            finally:
                slow.append(round(time.time() - t0, 1))
            status = m["status"]
            if status != "producing":
                break
        print(f"on-air seen: {seen_on_air}; poll latencies(s): {slow}; final match: {m}")
        STATE["ai_status"] = status
        assert seen_on_air and "Showcase" in str(seen_on_air.get("label")), f"on-air not seen: {seen_on_air}"
        assert status == "episode_live", f"status={status} error={m.get('error')}"
        ep_id = m["episode_id"]
        e = api("GET", f"/public/episodes/{ep_id}")
        assert e.status_code == 200 and e.json()["kind"] == "showcase" and "full_script" not in e.json()
        ids = [x["episode_id"] for x in api("GET", "/public/episodes?kind=showcase").json()["episodes"]]
        assert ep_id in ids
        assert ep_id in [x["episode_id"] for x in api("GET", "/public/episodes").json()["episodes"]]
