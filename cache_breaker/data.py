"""Deterministic fake data for the Kestrel Cycles support tools. No network."""

ORDERS: dict[str, dict] = {
    "KC-10482": {
        "order_id": "KC-10482",
        "status": "delivered",
        "first_name": "Dana",
        "ship_city": "Portland",
        "postcode_tail": "14",
        "currency": "USD",
        "order_value": 389.00,
        "carrier": "UPS",
        "delivered_on": "2026-12-11",
        "items": [
            {"sku": "KC-RACK-ALU-01", "name": "Alloy rear rack", "price": 89.00, "final_sale": False},
            {"sku": "KC-LGT-900", "name": "900-lumen front light", "price": 120.00, "final_sale": False},
            {"sku": "KC-PANNIER-30", "name": "30 L waterproof pannier pair", "price": 180.00, "final_sale": False},
        ],
        "tracking": [
            {"date": "2026-12-08", "event": "Shipped from Reno, NV"},
            {"date": "2026-12-10", "event": "Arrived at Portland, OR facility"},
            {"date": "2026-12-11", "event": "Delivered, left at front door"},
        ],
    },
    "KC-10517": {
        "order_id": "KC-10517",
        "status": "delivered",
        "first_name": "Dana",
        "ship_city": "Portland",
        "postcode_tail": "14",
        "currency": "USD",
        "order_value": 149.00,
        "carrier": "USPS",
        "delivered_on": "2026-12-03",
        "items": [
            {"sku": "KC-HLM-AERO-M", "name": "Aero road helmet, size M", "price": 149.00, "final_sale": False},
        ],
        "tracking": [
            {"date": "2026-11-29", "event": "Shipped from Reno, NV"},
            {"date": "2026-12-03", "event": "Delivered to mailbox"},
        ],
    },
    "KC-10533": {
        "order_id": "KC-10533",
        "status": "shipped",
        "first_name": "Sam",
        "ship_city": "Portland",
        "postcode_tail": "14",
        "currency": "USD",
        "order_value": 2499.00,
        "carrier": "FedEx Freight",
        "delivered_on": None,
        "items": [
            {"sku": "KC-EBK-TRAIL-L", "name": "Ridgeback e-MTB, size L", "price": 2499.00, "final_sale": False},
        ],
        "tracking": [
            {"date": "2026-12-12", "event": "Shipped from Reno, NV"},
            {"date": "2026-12-14", "event": "In transit, Sacramento, CA"},
        ],
    },
}

KB_ARTICLES: list[dict] = [
    {"id": "kb-101", "title": "My parcel says delivered but I can't find it",
     "body": "Check with neighbours, reception and safe places, and wait 24 hours. "
             "After 24 hours we open a carrier investigation (up to 5 business days) "
             "and then send a replacement or full refund.",
     "tags": ["delivered", "missing", "not received", "package", "parcel", "lost", "stolen"]},
    {"id": "kb-204", "title": "How long do refunds take?",
     "body": "We issue the refund within 2 business days of receiving your return. "
             "Card refunds take 3-10 business days to appear; PayPal usually within 24 hours.",
     "tags": ["refund", "how long", "timing", "card", "bank", "paypal"]},
    {"id": "kb-210", "title": "Returning a helmet",
     "body": "Helmets can be returned within 30 days if unworn with the visor film on. "
             "Wrong-size returns ship free.",
     "tags": ["helmet", "return", "size", "exchange"]},
    {"id": "kb-305", "title": "Assembling your new bike",
     "body": "Bikes arrive 90% assembled. Watch kestrel.example/build for the 15-minute guide.",
     "tags": ["assembly", "bike", "build", "setup"]},
    {"id": "kb-412", "title": "E-bike battery care and safety",
     "body": "Store at 30-60% charge, avoid heat. Stop using a swollen or hot battery immediately.",
     "tags": ["battery", "e-bike", "charging", "safety"]},
]

VALID_REASONS = {"wrong_size", "changed_mind", "faulty", "damaged", "wrong_item", "not_received"}
VALID_CATEGORIES = {
    "carrier_delay", "missing_package", "damaged_item", "refund_request", "warranty",
    "price_adjustment", "account_change", "safety", "human_escalation",
}
VALID_PRIORITIES = {"low", "normal", "high", "urgent"}

# "Today" for the fake back office, fixed so eligibility checks are deterministic.
TODAY = "2026-12-16"
