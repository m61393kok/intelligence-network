# Seed / clean a TEST_ company + TEST_ provider (approved intro) for Deal Room UI tests: python ui_seed_crm.py seed|clean
import os
import sys
from datetime import datetime, timedelta, timezone
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv("/app/backend/.env")
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
now = datetime.now(timezone.utc)
UID, TOK, PID, CP = "TEST_crm_ui_co", "TEST_crm_ui_token", "TEST_prof_crm_ui_co", "cp_TEST_crm_ui"


def seed():
    db.users.update_one({"user_id": UID}, {"$set": {"user_id": UID, "email": "delivered@resend.dev", "name": "TEST_CrmUi", "role": "user", "created_at": now.isoformat()}}, upsert=True)
    db.user_sessions.update_one({"session_token": TOK}, {"$set": {"session_token": TOK, "user_id": UID, "created_at": now, "expires_at": now + timedelta(days=2)}}, upsert=True)
    db.match_profiles.update_one({"user_id": UID}, {"$set": {"user_id": UID, "profile_id": PID, "role": "company", "name": "TEST_CrmUiCo", "headline": "TEST",
                                                             "about": "TEST profile", "sectors": ["Fintech"], "stage": "Growth", "stages": ["Growth"], "amount_min": 3000000,
                                                             "amount_max": 3000000, "region": "International", "seeking": ["investors"], "project_tier": "seeker_1",
                                                             "created_at": now.isoformat(), "updated_at": now.isoformat()}}, upsert=True)
    db.seeker_subscriptions.update_one({"stripe_subscription_id": f"sub_fake_{UID}"}, {"$set": {"user_id": UID, "lookup_key": "seeker_1_monthly", "tier": "seeker_1",
                                                                                              "status": "active", "stripe_subscription_id": f"sub_fake_{UID}", "updated_at": now.isoformat()}}, upsert=True)
    db.capital_providers.update_one({"provider_id": CP}, {"$set": {"provider_id": CP, "name": "TEST_UiCapital", "status": "approved", "category": "Venture Capital",
                                                                   "industries": ["Fintech"], "stages": ["Growth"], "check_min_usd": 1000000, "check_max_usd": 5000000,
                                                                   "hq_city": "Berlin", "hq_country": "Germany", "continents": ["Europe"], "countries": ["Germany"],
                                                                   "description": "TEST provider", "website": "https://example.com",
                                                                   "contact": {"email": {"value": "delivered@resend.dev", "source": "https://example.com"}}}}, upsert=True)
    db.vault_intros.update_one({"profile_id": PID, "provider_id": CP}, {"$set": {"intro_id": "vi_TEST_crm_ui", "profile_id": PID, "user_id": UID, "provider_id": CP,
                                                                                "status": "approved", "created_at": now.isoformat()}}, upsert=True)
    print("seeded")


def clean():
    for c in ("crm_saved_searches", "crm_lists", "crm_notes", "crm_deals", "crm_sequences", "crm_enrollments", "crm_meetings", "crm_messages", "crm_reminders", "vault_intros"):
        print(c, db[c].delete_many({"profile_id": PID}).deleted_count)
    db.crm_suppressions.delete_many({"email": "delivered@resend.dev"})
    db.capital_providers.delete_one({"provider_id": CP})
    for c in ("match_profiles", "seeker_subscriptions", "users"):
        db[c].delete_many({"user_id": UID})
    db.user_sessions.delete_many({"session_token": TOK})
    print("cleaned")


if __name__ == "__main__":
    seed() if sys.argv[1] == "seed" else clean()
