# Iteration 14 UI seed: TEST company (listeners on) + TEST investor matched, TEST company w/o listeners. `python ui_seed_iter14.py clean` removes them.
import os
import sys
import requests
from datetime import datetime, timezone, timedelta
from pymongo import MongoClient

BASE = os.environ["REACT_APP_BACKEND_URL"].rstrip("/")
mdb = MongoClient(os.environ["MONGO_URL"])["test_database"]
U = {"co": "t14ui-co", "inv": "t14ui-inv", "nol": "t14ui-nolisten"}
TOK = {k: f"TEST_ui14_{k}" for k in U}


def clean():
    pids = [p["profile_id"] for p in mdb.match_profiles.find({"user_id": {"$in": list(U.values())}})]
    mids = [m["match_id"] for m in mdb.matches.find({"profile_ids": {"$in": pids}})]
    mdb.match_messages.delete_many({"match_id": {"$in": mids}})
    mdb.matches.delete_many({"match_id": {"$in": mids}})
    mdb.match_likes.delete_many({"$or": [{"from_profile": {"$in": pids}}, {"to_profile": {"$in": pids}}]})
    mdb.match_scores.delete_many({"key": {"$regex": "|".join(pids) or "^$x"}})
    mdb.showcase_interest.delete_many({"$or": [{"profile_id": {"$in": pids}}, {"user_id": {"$in": list(U.values())}}]})
    mdb.spotlight_payments.delete_many({"user_id": {"$in": list(U.values())}})
    mdb.match_profiles.delete_many({"user_id": {"$in": list(U.values())}})
    mdb.users.delete_many({"user_id": {"$in": list(U.values())}})
    mdb.user_sessions.delete_many({"session_token": {"$in": list(TOK.values())}})
    mdb.payment_transactions.delete_many({"session_id": {"$in": [f"TEST_cs_{u}" for u in U.values()]}})


def api(m, p, k, **kw):
    r = requests.request(m, f"{BASE}/api{p}", headers={"Authorization": f"Bearer {TOK[k]}"}, timeout=60, **kw)
    r.raise_for_status()
    return r.json()


if __name__ == "__main__":
    clean()
    if len(sys.argv) > 1 and sys.argv[1] == "clean":
        print("cleaned")
        sys.exit()
    now = datetime.now(timezone.utc)
    names = {"co": "Alicia TESTco", "inv": "Victor TESTinv", "nol": "Nora TESTnol"}
    for k, uid in U.items():
        mdb.users.insert_one({"user_id": uid, "email": f"{uid}@example.com", "name": names[k], "role": "user", "created_at": now.isoformat()})
        mdb.user_sessions.insert_one({"session_token": TOK[k], "user_id": uid, "session_id": f"TEST_{uid}",
                                      "created_at": now.isoformat(), "expires_at": (now + timedelta(days=1)).isoformat()})
        mdb.payment_transactions.insert_one({"session_id": f"TEST_cs_{uid}", "user_id": uid, "lookup_key": "insider_monthly", "tier": "insider",
                                             "amount": 19, "payment_status": "paid", "status": "completed", "updated_at": now.isoformat(), "created_at": now.isoformat()})
    co = api("PUT", "/match/profile", "co", json=dict(role="company", name="TEST_Brightwave Analytics Holdings International", headline="Retail analytics platform",
             about="We build analytics software for mid-size retail chains in the US.", sectors=["Fintech"], stage="Growth", amount_min=3_000_000,
             amount_max=3_000_000, region="Northeast", seeking=["investors", "listeners"]))
    inv = api("PUT", "/match/profile", "inv", json=dict(role="investor", name="TEST_Northbridge Venture Capital Partners Fund", headline="Growth checks for fintech",
              about="We write growth checks into fintech and analytics software.", sectors=["Fintech"], stages=["Growth"], amount_min=1_000_000,
              amount_max=10_000_000, region="Northeast"))
    nol = api("PUT", "/match/profile", "nol", json=dict(role="company", name="TEST_Quietco", headline="Quiet company here",
              about="We do not want listeners on the public showcase page.", sectors=["Fintech"], stage="Growth", amount_min=1, amount_max=1,
              region="Northeast", seeking=["investors"]))
    api("POST", "/match/decide", "inv", json={"profile_id": co["profile_id"], "decision": "yes"})
    m = api("POST", "/match/decide", "co", json={"profile_id": inv["profile_id"], "decision": "yes"})
    api("POST", f"/match/matches/{m['match_id']}/messages", "inv", json={"body": "Hi from Northbridge, keen to chat"})
    print({"co": co["profile_id"], "inv": inv["profile_id"], "nol": nol["profile_id"], "match": m["match_id"]})
