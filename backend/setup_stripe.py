import os
import stripe
from pathlib import Path
from dotenv import load_dotenv

load_dotenv(Path(__file__).parent / ".env")
stripe.api_key = os.environ.get("STRIPE_SECRET_KEY") or "sk_test_emergent"

CATALOG = [
    {
        "emergent_product_id": "wsi_insider",
        "name": "WST Insider",
        "tax_code": "txcd_10302000",
        "prices": [
            {"lookup_key": "insider_monthly", "amount": 1900, "currency": "usd", "interval": "month"},
            {"lookup_key": "insider_yearly", "amount": 19000, "currency": "usd", "interval": "year"},
        ],
    },
    {
        "emergent_product_id": "wsi_inner_circle",
        "name": "WST Inner Circle",
        "tax_code": "txcd_10302000",
        "prices": [
            {"lookup_key": "inner_circle_monthly", "amount": 4900, "currency": "usd", "interval": "month"},
            {"lookup_key": "inner_circle_yearly", "amount": 49000, "currency": "usd", "interval": "year"},
        ],
    },
]


def get_or_create_product(entry):
    for p in stripe.Product.list(active=True).auto_paging_iter():
        if p.to_dict().get("metadata", {}).get("emergent_product_id") == entry["emergent_product_id"]:
            return p
    return stripe.Product.create(name=entry["name"], tax_code=entry.get("tax_code"),
        metadata={"managed_by": "emergent", "emergent_product_id": entry["emergent_product_id"]})


def main():
    for entry in CATALOG:
        product = get_or_create_product(entry)
        for p in entry["prices"]:
            existing = stripe.Price.list(lookup_keys=[p["lookup_key"]], active=True, limit=1).data
            if existing and (existing[0].unit_amount != p["amount"] or existing[0].currency != p["currency"]):
                stripe.Price.modify(existing[0].id, active=False)
                existing = []
            if not existing:
                kwargs = dict(product=product.id, unit_amount=p["amount"], currency=p["currency"],
                    lookup_key=p["lookup_key"], transfer_lookup_key=True)
                if p.get("interval"):
                    kwargs["recurring"] = {"interval": p["interval"]}
                stripe.Price.create(**kwargs)
            print("ok", p["lookup_key"])
    ensure_portal()


def ensure_portal():
    products = []
    for entry in CATALOG:
        product = get_or_create_product(entry)
        price_ids = [stripe.Price.list(lookup_keys=[p["lookup_key"]], active=True, limit=1).data[0].id for p in entry["prices"]]
        products.append({"product": product.id, "prices": price_ids})
    features = {
        "subscription_update": {"enabled": True, "default_allowed_updates": ["price"], "products": products,
                                "proration_behavior": "create_prorations"},
        "subscription_cancel": {"enabled": True, "mode": "at_period_end"},
        "payment_method_update": {"enabled": True},
        "invoice_history": {"enabled": True},
    }
    business = {"headline": "THE WALL STREET INTELLIGENCE — manage your membership"}
    existing = [c for c in stripe.billing_portal.Configuration.list(limit=10).data if c.is_default]
    if existing:
        stripe.billing_portal.Configuration.modify(existing[0].id, features=features, business_profile=business)
    else:
        stripe.billing_portal.Configuration.create(features=features, business_profile=business)
    print("portal configured")


if __name__ == "__main__":
    main()
