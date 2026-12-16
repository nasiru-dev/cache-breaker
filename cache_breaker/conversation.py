"""The scripted 8-turn customer conversation used by every session.

mock_tools describes what the MOCK model does on that turn (tool name + args). The
real model ignores it and decides for itself.
"""

SCRIPT: list[dict] = [
    {"user": "Hi, my order KC-10482 hasn't arrived yet. Can you check where it is?",
     "mock_tools": [("lookup_order", {"order_id": "KC-10482"})]},
    {"user": "It says delivered on the 11th but there was nothing at my door. I already asked my neighbours. What are my options?",
     "mock_tools": [("search_kb", {"query": "delivered but missing package not received"})]},
    {"user": "Separate thing: the helmet in order KC-10517 is the wrong size. Can I return it for a refund?",
     "mock_tools": [("lookup_order", {"order_id": "KC-10517"}),
                    ("check_refund_eligibility", {"order_id": "KC-10517", "sku": "KC-HLM-AERO-M", "reason": "wrong_size"})]},
    {"user": "OK. How long will the refund take to show up on my Visa card?",
     "mock_tools": [("search_kb", {"query": "how long refund card"})]},
    {"user": "Can you also check KC-99999? My partner ordered something last week.",
     "mock_tools": [("lookup_order", {"order_id": "KC-99999"})]},
    {"user": "Sorry, typo. It's KC-10533.",
     "mock_tools": [("lookup_order", {"order_id": "KC-10533"})]},
    {"user": "Please open a ticket for the missing package from the first order, and start the helmet refund too.",
     "mock_tools": [("create_ticket", {"order_id": "KC-10482", "category": "missing_package", "priority": "high",
                                       "summary": "UPS marked KC-10482 delivered on 2026-12-11; customer has not received it after checking with neighbours."}),
                    ("create_ticket", {"order_id": "KC-10517", "category": "refund_request", "priority": "normal",
                                       "summary": "Wrong-size return of helmet KC-HLM-AERO-M; eligible, free return label."})]},
    {"user": "Thanks! Can you give me a quick summary of everything we did today?",
     "mock_tools": []},
]

TURNS = len(SCRIPT)
