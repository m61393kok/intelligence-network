# Iteration 14: decide role-gating fix, interest dedupe, public showcase spotlight ordering, Spotlight checkout, in-app messaging
import os
import uuid
import concurrent.futures as cf
from datetime import datetime, timezone, timedelta

import pytest
import requests
from pymongo import MongoClient

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/")
mdb = MongoClient(os.environ.get("MONGO_URL"))["test_database"]
RUN = uuid.uuid4().hex[:6]
USERS = {k: f"t14-{k}-{RUN}" for k in ("inv", "cust", "colist", "coinv", "out", "listener")}
TOK = {k: f"TEST_tok14_{k}_{RUN}" for k in USERS}
FREE = "test_free_token"
S = {}

PROFILES = {
    "inv": dict(role="investor", name=f"TEST_Inv14 {RUN}", headline="Seed capital for fintech", about="We write seed and growth checks into fintech software.",
                sectors=["Fintech"], stages=["Growth"], amount_min=1_000_000, amount_max=10_000_000, region="Northeast"),
    "cust": dict(role="customer", name=f"TEST_Cust14 {RUN}", headline="Retail chain buying software", about="We buy bookkeeping and AI software for 200 stores.",
                 sectors=["Fintech"], stages=["Growth"], amount_min=50_000, amount_max=500_000, region="Northeast"),
    # company seeking only customers + listeners (NOT investors)
    "colist": dict(role="company", name=f"TEST_CoList14 {RUN}", headline="Inventory AI for retail", about="Inventory forecasting AI for consumer retail chains.",
                   sectors=["Fintech"], stage="Growth", amount_min=2_000_000, amount_max=2_000_000, region="Northeast",
                   seeking=["customers", "listeners"]),
    # company seeking only investors (NOT customers, no listeners)
    "coinv": dict(role="company", name=f"TEST_CoInv14 {RUN}", headline="Payments infra for SMBs", about="We run payment rails for small businesses in the US.",
                  sectors=["Fintech"], stage="Growth", amount_min=3_000_000, amount_max=3_000_000, region="Northeast", seeking=["investors"]),
}


def api(method, path, token=None, **kw):
    return requests.request(method, f"{BASE_URL}/api{path}", headers={"Authorization": f"Bearer {token}"} if token else {}, timeout=60, **kw)


@pytest.fixture(scope="module", autouse=True)
def seed():
    now = datetime.now(timezone.utc)
    for k, uid in USERS.items():
        mdb.users.insert_one({"user_id": uid, "email": f"{uid}@example.com", "name": f"TEST{k} User", "role": "user", "created_at": now.isoformat()})
        mdb.user_sessions.insert_one({"session_token": TOK[k], "user_id": uid, "session_id": f"TEST_{uid}",
                                      "created_at": now.isoformat(), "expires_at": (now + timedelta(days=1)).isoformat()})
        if k != "listener":
            mdb.payment_transactions.insert_one({"session_id": f"TEST_cs_{uid}", "user_id": uid, "lookup_key": "insider_monthly", "tier": "insider",
                                                 "amount": 19, "payment_status": "paid", "status": "completed", "updated_at": now.isoformat(),
                                                 "created_at": now.isoformat()})
    for k, p in PROFILES.items():
        r = api("PUT", "/match/profile", TOK[k], json=p)
        assert r.status_code == 200, r.text
        S[k] = r.json()["profile_id"]
    yield
    pids = list(S.values())
    mids = [m["match_id"] for m in mdb.matches.find({"profile_ids": {"$in": pids}}, {"match_id": 1})]
    mdb.match_messages.delete_many({"match_id": {"$in": mids}})
    mdb.matches.delete_many({"match_id": {"$in": mids}})
    mdb.match_likes.delete_many({"$or": [{"from_profile": {"$in": pids}}, {"to_profile": {"$in": pids}}]})
    mdb.match_scores.delete_many({"key": {"$regex": "|".join(pids)}})
    mdb.showcase_interest.delete_many({"profile_id": {"$in": pids}})
    mdb.spotlight_payments.delete_many({"user_id": {"$in": list(USERS.values())}})
    mdb.match_profiles.delete_many({"user_id": {"$in": list(USERS.values())}})
    mdb.users.delete_many({"user_id": {"$in": list(USERS.values())}})
    mdb.user_sessions.delete_many({"session_token": {"$in": list(TOK.values())}})
    mdb.payment_transactions.delete_many({"session_id": {"$in": [f"TEST_cs_{u}" for u in USERS.values()]}})


# ---- decide role gating ----
class TestDecideGating:
    def test_investor_to_company_not_seeking_investors_404(self):
        r = api("POST", "/match/decide", TOK["inv"], json={"profile_id": S["colist"], "decision": "yes"})
        assert r.status_code == 404
        r = api("POST", "/match/decide", TOK["inv"], json={"profile_id": S["colist"], "decision": "no"})
        assert r.status_code == 404

    def test_customer_to_company_not_seeking_customers_404(self):
        assert api("POST", "/match/decide", TOK["cust"], json={"profile_id": S["coinv"], "decision": "yes"}).status_code == 404

    def test_company_to_unwanted_role_404(self):
        # coinv doesn't seek customers -> can't say yes to a customer
        assert api("POST", "/match/decide", TOK["coinv"], json={"profile_id": S["cust"], "decision": "yes"}).status_code == 404

    def test_valid_mutual_yes_creates_match(self):
        a = api("POST", "/match/decide", TOK["inv"], json={"profile_id": S["coinv"], "decision": "yes"})
        assert a.status_code == 200 and a.json()["matched"] is False
        b = api("POST", "/match/decide", TOK["coinv"], json={"profile_id": S["inv"], "decision": "yes"})
        assert b.status_code == 200 and b.json()["matched"] is True
        S["match"] = b.json()["match_id"]


# ---- interest dedupe ----
class TestInterest:
    def test_parallel_double_post_no_duplicates(self):
        with cf.ThreadPoolExecutor(4) as ex:
            res = list(ex.map(lambda _: api("POST", f"/showcase/{S['colist']}/interest", TOK["listener"]), range(4)))
        assert all(r.status_code == 200 for r in res), [r.text for r in res]
        n = mdb.showcase_interest.count_documents({"profile_id": S["colist"], "user_id": USERS["listener"]})
        assert n <= 1
        pub = {c["profile_id"]: c for c in api("GET", "/public/showcase").json()["companies"]}
        assert pub[S["colist"]]["interest"] == mdb.showcase_interest.count_documents({"profile_id": S["colist"]})

    def test_own_card_interest_404(self):
        assert api("POST", f"/showcase/{S['colist']}/interest", TOK["colist"]).status_code == 404


# ---- public showcase spotlight ordering ----
class TestPublicShowcase:
    def test_spotlight_first_and_no_leaks(self):
        future = (datetime.now(timezone.utc) + timedelta(days=3)).isoformat()
        mdb.match_profiles.update_one({"profile_id": S["colist"]}, {"$set": {"spotlight_until": future}})
        d = api("GET", "/public/showcase").json()["companies"]
        assert d[0]["spotlight"] is True
        mine = [c for c in d if c["profile_id"] == S["colist"]][0]
        assert mine["spotlight"] is True
        assert d.index(mine) < len([c for c in d if c["spotlight"]])
        for c in d:
            for k in ("user_id", "email", "spotlight_until", "_id"):
                assert k not in c

    def test_expired_spotlight_false(self):
        past = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat()
        mdb.match_profiles.update_one({"profile_id": S["colist"]}, {"$set": {"spotlight_until": past}})
        d = api("GET", "/public/showcase").json()["companies"]
        mine = [c for c in d if c["profile_id"] == S["colist"]][0]
        assert mine["spotlight"] is False
        mdb.match_profiles.update_one({"profile_id": S["colist"]}, {"$unset": {"spotlight_until": ""}})


# ---- spotlight checkout ----
class TestSpotlight:
    def test_plans(self):
        d = api("GET", "/spotlight/plans").json()
        assert d["week"]["amount"] == 299.99 and d["week"]["days"] == 7
        assert d["month"]["amount"] == 499.99 and d["month"]["days"] == 30

    def test_checkout_company_with_listeners(self):
        r = api("POST", "/spotlight/checkout", TOK["colist"], json={"plan": "week", "origin_url": BASE_URL})
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["checkout_url"].startswith("https://checkout.stripe.com") and d["session_id"].startswith("cs_")
        S["sess"] = d["session_id"]

    def test_checkout_rejections(self):
        assert api("POST", "/spotlight/checkout", TOK["inv"], json={"plan": "week", "origin_url": BASE_URL}).status_code == 400
        assert api("POST", "/spotlight/checkout", TOK["cust"], json={"plan": "month", "origin_url": BASE_URL}).status_code == 400
        assert api("POST", "/spotlight/checkout", TOK["coinv"], json={"plan": "week", "origin_url": BASE_URL}).status_code == 400
        assert api("POST", "/spotlight/checkout", FREE, json={"plan": "week", "origin_url": BASE_URL}).status_code == 403
        assert api("POST", "/spotlight/checkout", TOK["colist"], json={"plan": "year", "origin_url": BASE_URL}).status_code == 422
        assert api("POST", "/spotlight/checkout", None, json={"plan": "week", "origin_url": BASE_URL}).status_code == 401

    def test_status_owner_pending_others_404(self):
        r = api("GET", f"/spotlight/status/{S['sess']}", TOK["colist"])
        assert r.status_code == 200 and r.json()["payment_status"] == "pending" and r.json()["spotlight_until"] is None
        assert api("GET", f"/spotlight/status/{S['sess']}", TOK["inv"]).status_code == 404
        assert api("GET", "/spotlight/status/cs_test_nonexistent", TOK["colist"]).status_code == 404


# ---- messaging ----
class TestMessaging:
    def test_empty_then_send(self):
        mid = S["match"]
        r = api("GET", f"/match/matches/{mid}/messages", TOK["inv"])
        assert r.status_code == 200 and r.json()["messages"] == []
        r = api("POST", f"/match/matches/{mid}/messages", TOK["coinv"], json={"body": "  Hello from TEST co  "})
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["mine"] is True and d["body"] == "Hello from TEST co" and "sender_id" not in d

    def test_unread_and_reset(self):
        mid = S["match"]
        ms = {m["match_id"]: m for m in api("GET", "/match/matches", TOK["inv"]).json()["matches"]}
        assert ms[mid]["unread"] == 1
        ms2 = {m["match_id"]: m for m in api("GET", "/match/matches", TOK["coinv"]).json()["matches"]}
        assert ms2[mid]["unread"] == 0
        msgs = api("GET", f"/match/matches/{mid}/messages", TOK["inv"]).json()["messages"]
        assert len(msgs) == 1 and msgs[0]["mine"] is False and "sender_id" not in msgs[0]
        ms = {m["match_id"]: m for m in api("GET", "/match/matches", TOK["inv"]).json()["matches"]}
        assert ms[mid]["unread"] == 0

    def test_access_control_and_validation(self):
        mid = S["match"]
        assert api("GET", f"/match/matches/{mid}/messages", TOK["cust"]).status_code == 404
        assert api("POST", f"/match/matches/{mid}/messages", TOK["cust"], json={"body": "hi"}).status_code == 404
        assert api("GET", f"/match/matches/{mid}/messages", FREE).status_code == 403
        assert api("POST", f"/match/matches/{mid}/messages", TOK["inv"], json={"body": ""}).status_code == 422
        assert api("POST", f"/match/matches/{mid}/messages", TOK["inv"], json={"body": "x" * 1001}).status_code == 422
        assert api("POST", f"/match/matches/{mid}/messages", TOK["inv"], json={"body": "   "}).status_code == 400
        assert api("POST", f"/match/matches/{mid}/messages", TOK["inv"], json={"body": "x" * 1000}).status_code == 200

    def test_rate_limit(self):
        mid = S["match"]
        codes = [api("POST", f"/match/matches/{mid}/messages", TOK["inv"], json={"body": f"spam {i}"}).status_code for i in range(21)]
        # inv already sent 1 in previous test -> 19 more allowed, then 429
        assert codes.count(200) == 19 and codes[-1] == 429, codes
