# Seed / cleanup TEST_ users for Investor Vault tests (usage: python vault_seed.py seed|clean)
import os
import sys
from datetime import datetime, timedelta, timezone
from pymongo import MongoClient
from dotenv import load_dotenv

load_dotenv("/app/backend/.env")
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
now = datetime.now(timezone.utc)

USERS = [
    # user_id, token, role, sectors, seeker
    ("test-vault-co1", "test_vault_co1_token", "company", ["Fintech", "AI & Software"], True),
    ("test-vault-co2", "test_vault_co2_token", "company", ["Energy"], True),
    ("test-vault-inv", "test_vault_inv_token", "investor", ["Fintech"], False),
    ("test-vault-cust", "test_vault_cust_token", "customer", ["Fintech"], False),
]


def seed():
    for uid, tok, role, sectors, seeker in USERS:
        db.users.update_one({"user_id": uid}, {"$set": {"user_id": uid, "email": f"{uid}@example.com", "name": f"TEST_{uid}",
                                                         "role": "user", "created_at": now.isoformat()}}, upsert=True)
        db.user_sessions.update_one({"session_token": tok}, {"$set": {"session_token": tok, "user_id": uid, "created_at": now,
                                                                       "expires_at": now + timedelta(days=3)}}, upsert=True)
        prof = {"user_id": uid, "profile_id": f"TEST_prof_{uid}", "role": role, "name": f"TEST_{uid}", "headline": "TEST",
                "about": "TEST profile", "sectors": sectors, "stage": "Growth", "stages": ["Growth"], "amount_min": 3000000,
                "amount_max": 3000000, "region": "International", "seeking": ["investors"], "created_at": now.isoformat(),
                "updated_at": now.isoformat()}
        if role == "company":
            prof["project_tier"] = "seeker_1"
        db.match_profiles.update_one({"user_id": uid}, {"$set": prof}, upsert=True)
        if seeker:
            db.seeker_subscriptions.update_one({"stripe_subscription_id": f"sub_fake_{uid}"}, {"$set": {
                "user_id": uid, "lookup_key": "seeker_1_monthly", "tier": "seeker_1", "status": "active",
                "stripe_subscription_id": f"sub_fake_{uid}", "updated_at": now.isoformat()}}, upsert=True)
    print("seeded")


def clean():
    uids = [u[0] for u in USERS]
    profs = [f"TEST_prof_{u}" for u in uids]
    print("intros", db.vault_intros.delete_many({"profile_id": {"$in": profs}}).deleted_count)
    print("subs", db.seeker_subscriptions.delete_many({"stripe_subscription_id": {"$in": [f"sub_fake_{u}" for u in uids]}}).deleted_count)
    print("profiles", db.match_profiles.delete_many({"profile_id": {"$in": profs}}).deleted_count)
    print("sessions", db.user_sessions.delete_many({"session_token": {"$in": [u[1] for u in USERS]}}).deleted_count)
    print("users", db.users.delete_many({"user_id": {"$in": uids}}).deleted_count)


if __name__ == "__main__":
    seed() if sys.argv[1] == "seed" else clean()
