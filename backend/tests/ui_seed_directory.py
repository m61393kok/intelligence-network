# Seed/cleanup TEST_ directory listings for UI testing. usage: python ui_seed_directory.py seed|clean
import os, sys, json
from datetime import datetime, timedelta, timezone
from pymongo import MongoClient
from dotenv import load_dotenv

load_dotenv("/app/backend/.env")
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
IDS = ["pl_TESTUIprem", "pl_TESTUIfeat", "pl_TESTUIlist", "pl_TESTUIpend1", "pl_TESTUIpend2"]
now = datetime.now(timezone.utc)
if sys.argv[1] == "seed":
    base = {"category": "Legal & compliance", "tagline": "TEST tagline for UI", "description": "TEST description for UI testing purposes.",
            "website": "https://example.com", "email": "test_ui@example.com", "phone": "+1 555 0100", "city": "Lagos", "country": "Nigeria",
            "user_id": "test-pay-user", "owner_email": "delivered@resend.dev", "created_at": now.isoformat(), "approved_at": now.isoformat(),
            "live_until": (now + timedelta(days=30)).isoformat(), "status": "live"}
    docs = [dict(base, listing_id=IDS[0], plan="premier", name="TEST_UI Premier Bank", category="Banking, insurance & finance"),
            dict(base, listing_id=IDS[1], plan="featured", name="TEST_UI Featured Law"),
            dict(base, listing_id=IDS[2], plan="listing", name="TEST_UI Basic Accountants", category="Accounting, tax & audit", website=""),
            dict(base, listing_id=IDS[3], plan="listing", name="TEST_UI Pending Approve", status="pending_review", paid_session="cs_TEST_ui1", live_until=None, approved_at=None),
            dict(base, listing_id=IDS[4], plan="featured", name="TEST_UI Pending Reject", status="pending_review", paid_session="cs_TEST_ui2", live_until=None, approved_at=None)]
    db.directory_listings.delete_many({"listing_id": {"$in": IDS}})
    db.directory_listings.insert_many(docs)
    print("seeded")
else:
    print(db.directory_listings.delete_many({"listing_id": {"$in": IDS}}).deleted_count)
    print(db.directory_payments.delete_many({"listing_id": {"$in": IDS}}).deleted_count)
