# Seed/cleanup helper for iteration 13 matchmaking UI tests. Usage: python ui_seed_matchmaking.py seed|clean
import os
import sys
from datetime import datetime, timezone, timedelta

import requests
from pymongo import MongoClient

BASE = os.environ["REACT_APP_BACKEND_URL"].rstrip("/") + "/api"
mdb = MongoClient(os.environ.get("MONGO_URL", "mongodb://localhost:27017"))["test_database"]
USERS = {"t1ui-inv": "TEST_ui_inv_tok", "t1ui-new": "TEST_ui_new_tok"}
LEDGERLINE = "15d8aaa9-e204-4886-973f-26a9303f5bed"


def seed():
    now = datetime.now(timezone.utc)
    for uid, tok in USERS.items():
        mdb.users.insert_one({"user_id": uid, "email": f"{uid}@example.com", "name": f"TEST {uid}", "role": "user", "created_at": now.isoformat()})
        mdb.user_sessions.insert_one({"session_token": tok, "user_id": uid, "session_id": f"TEST_{uid}", "created_at": now.isoformat(),
                                      "expires_at": (now + timedelta(days=1)).isoformat()})
        mdb.payment_transactions.insert_one({"session_id": f"TEST_cs_{uid}", "user_id": uid, "lookup_key": "insider_monthly", "tier": "insider",
                                             "amount": 19, "payment_status": "paid", "status": "completed", "updated_at": now.isoformat()})
    h = {"Authorization": "Bearer TEST_ui_inv_tok"}
    r = requests.put(f"{BASE}/match/profile", headers=h, json=dict(
        role="investor", name="TEST_UI Northwind Capital", headline="Growth checks for retail fintech",
        about="We back growth-stage fintech and AI software companies selling to retailers.", sectors=["Fintech", "AI & Software"],
        stages=["Growth"], amount_min=1_000_000, amount_max=8_000_000, region="Northeast"))
    print(r.status_code, r.json().get("profile_id"))
    print(requests.post(f"{BASE}/match/decide", headers=h, json={"profile_id": LEDGERLINE, "decision": "yes"}).json())


def clean():
    uids = list(USERS)
    pids = [p["profile_id"] for p in mdb.match_profiles.find({"user_id": {"$in": uids}})]
    mids = [m["match_id"] for m in mdb.matches.find({"profile_ids": {"$in": pids}})] if pids else []
    print("clean", pids, mids)
    if mids:
        mdb.matches.delete_many({"match_id": {"$in": mids}})
    if pids:
        mdb.match_likes.delete_many({"$or": [{"from_profile": {"$in": pids}}, {"to_profile": {"$in": pids}}]})
        mdb.match_scores.delete_many({"key": {"$regex": "|".join(pids)}})
        mdb.showcase_interest.delete_many({"profile_id": {"$in": pids}})
    mdb.showcase_interest.delete_many({"user_id": {"$in": uids}})
    mdb.match_profiles.delete_many({"user_id": {"$in": uids}})
    mdb.users.delete_many({"user_id": {"$in": uids}})
    mdb.user_sessions.delete_many({"session_token": {"$in": list(USERS.values())}})
    mdb.payment_transactions.delete_many({"session_id": {"$in": [f"TEST_cs_{u}" for u in uids]}})


if __name__ == "__main__":
    seed() if sys.argv[1] == "seed" else clean()
