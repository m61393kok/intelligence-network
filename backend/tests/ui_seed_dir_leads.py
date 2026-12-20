# UI seed for directory leads/top badge tests: python ui_seed_dir_leads.py [seed|clean]
import os, sys
from datetime import datetime, timedelta, timezone
from pymongo import MongoClient
from dotenv import load_dotenv
load_dotenv("/app/backend/.env")
mdb = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
now = datetime.now(timezone.utc)
LAST = (now.replace(day=1) - timedelta(days=1)).strftime("%Y-%m")
IDS = ["pl_TESTui_lead1", "pl_TESTui_lead2"]
if sys.argv[1] == "clean":
    mdb.directory_listings.delete_many({"listing_id": {"$in": IDS}})
    mdb.directory_leads.delete_many({"listing_id": {"$in": IDS}})
    mdb.lead_throttle.delete_many({"kind": "dir_lead"})
    print("cleaned")
else:
    for i, lid in enumerate(IDS):
        mdb.directory_listings.delete_one({"listing_id": lid})
        mdb.directory_listings.insert_one({"listing_id": lid, "plan": "featured" if i == 0 else "listing", "name": f"TEST_UI Firm {i+1}",
            "category": "Legal & compliance", "tagline": "TEST tagline for UI", "description": "TEST description long enough for validation.",
            "website": "https://example.com", "email": "test_ui_firm@example.com", "phone": "", "city": "Nairobi", "country": "Kenya",
            "serves": ["Uganda"], "user_id": "test-pay-user", "owner_email": "test_ui_owner@example.com", "status": "live",
            "created_at": now.isoformat(), "approved_at": (now - timedelta(days=40)).isoformat(),
            "live_until": (now + timedelta(days=20)).isoformat(), "stats": {"view": 3},
            "monthly": {LAST: {"website": 900}} if i == 0 else {}})
    mdb.lead_throttle.delete_many({"kind": "dir_lead"})
    print("seeded", IDS)
