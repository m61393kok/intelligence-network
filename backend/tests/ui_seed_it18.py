# Seed / clean iteration-18 UI data (TEST_it18 company, 6 TEST providers, deals with amounts): python tests/ui_seed_it18.py seed|clean
import sys
sys.path.insert(0, "/app/backend/tests")
import test_business_reminders_schedules as t  # noqa: E402

if sys.argv[1] == "seed":
    t.clean(); t.seed()
    t.db.crm_deals.update_one({"profile_id": t.PID, "provider_id": t.CPS["remind"]}, {"$set": {"amount_usd": 100000}})
    t.db.crm_deals.update_one({"profile_id": t.PID, "provider_id": t.CPS["replied"]}, {"$set": {"amount_usd": 50000}})
    t.db.crm_deals.update_one({"profile_id": t.PID, "provider_id": t.CPS["passed"]}, {"$set": {"amount_usd": 900000}})
    print("seeded", t.TOK)
else:
    t.clean(); print("cleaned")
