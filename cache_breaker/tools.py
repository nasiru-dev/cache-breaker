"""The four support tools, backed by deterministic local data (cache_breaker.data).

Tools record their own calls/errors on the SessionContext so the experiment runner
can count tool calls and tool errors straight from the run, independently of Sentry.
"""

from __future__ import annotations

import hashlib
import json
from datetime import date

from agents import RunContextWrapper, function_tool

from .context import SessionContext
from .data import (
    KB_ARTICLES,
    ORDERS,
    TODAY,
    VALID_CATEGORIES,
    VALID_PRIORITIES,
    VALID_REASONS,
)


class ToolError(Exception):
    """Raised for tool failures. The Agents SDK turns it into an error string for the
    model, and the Sentry integration marks the execute_tool span as failed."""


def _record(ctx: SessionContext, name: str, args: dict, ok: bool, err: str | None = None) -> None:
    ctx.record_tool(name, args, ok, err)


def lookup_order_impl(ctx: SessionContext, order_id: str) -> str:
    """Look up a Kestrel Cycles order by its order number (format KC-12345).

    Args:
        order_id: The order number, for example KC-10482.
    """
    oid = order_id.strip().upper()
    order = ORDERS.get(oid)
    if order is None:
        _record(ctx, "lookup_order", {"order_id": order_id}, False, "order_not_found")
        raise ToolError(f"order_not_found: no order with id {oid}")
    _record(ctx, "lookup_order", {"order_id": order_id}, True)
    return json.dumps(order)


def check_refund_eligibility_impl(
    ctx: SessionContext, order_id: str, sku: str, reason: str
) -> str:
    """Check whether one order line can be returned for a refund.

    Args:
        order_id: The order number, for example KC-10517.
        sku: The SKU of the item on that order.
        reason: One of wrong_size, changed_mind, faulty, damaged, wrong_item, not_received.
    """
    args = {"order_id": order_id, "sku": sku, "reason": reason}
    order = ORDERS.get(order_id.strip().upper())
    if order is None:
        _record(ctx, "check_refund_eligibility", args, False, "order_not_found")
        raise ToolError("order_not_found")
    if reason not in VALID_REASONS:
        _record(ctx, "check_refund_eligibility", args, False, "invalid_reason")
        raise ToolError(f"invalid_reason: must be one of {sorted(VALID_REASONS)}")
    line = next((i for i in order["items"] if i["sku"] == sku.strip().upper()), None)
    if line is None:
        _record(ctx, "check_refund_eligibility", args, False, "sku_not_on_order")
        raise ToolError("sku_not_on_order")
    _record(ctx, "check_refund_eligibility", args, True)
    if order["delivered_on"] is None:
        return json.dumps({"eligible": False, "reason_code": "not_delivered_yet"})
    age = (date.fromisoformat(TODAY) - date.fromisoformat(order["delivered_on"])).days
    if line["final_sale"] and reason not in {"faulty", "damaged", "wrong_item"}:
        return json.dumps({"eligible": False, "reason_code": "final_sale"})
    if age > 30:
        return json.dumps({"eligible": False, "reason_code": "outside_window", "days_since_delivery": age})
    free = reason in {"wrong_size", "faulty", "damaged", "wrong_item"}
    fee = 0.0 if free else 7.95
    return json.dumps({
        "eligible": True,
        "reason_code": "within_window",
        "days_since_delivery": age,
        "refund_amount": round(line["price"] - fee, 2),
        "return_label_fee": fee,
        "currency": order["currency"],
    })


def search_kb_impl(ctx: SessionContext, query: str) -> str:
    """Search the Kestrel Cycles help centre. Returns up to 2 matching articles.

    Args:
        query: A short natural-language search query.
    """
    q = query.lower()
    scored = []
    for a in KB_ARTICLES:
        score = sum(1 for t in a["tags"] if t in q) + sum(1 for w in a["title"].lower().split() if len(w) > 3 and w in q)
        if score:
            scored.append((score, a["id"], a))
    scored.sort(key=lambda x: (-x[0], x[1]))
    hits = [{"id": a["id"], "title": a["title"], "excerpt": a["body"]} for _, _, a in scored[:2]]
    _record(ctx, "search_kb", {"query": query}, True)
    return json.dumps({"results": hits})


def create_ticket_impl(
    ctx: RunContextWrapper[SessionContext], order_id: str, category: str, priority: str, summary: str
) -> str:
    """Open a ticket for the human support team.

    Args:
        order_id: The related order number, for example KC-10482.
        category: carrier_delay, missing_package, damaged_item, refund_request, warranty,
            price_adjustment, account_change, safety or human_escalation.
        priority: low, normal, high or urgent.
        summary: One or two factual sentences describing the issue.
    """
    args = {"order_id": order_id, "category": category, "priority": priority, "summary": summary}
    if category not in VALID_CATEGORIES:
        _record(ctx, "create_ticket", args, False, "invalid_category")
        raise ToolError("invalid_category")
    if priority not in VALID_PRIORITIES:
        _record(ctx, "create_ticket", args, False, "invalid_priority")
        raise ToolError("invalid_priority")
    # Deterministic ticket number: same session + order + category => same ticket.
    digest = hashlib.sha256(f"{ctx.session_id}|{order_id}|{category}".encode()).hexdigest()
    ticket = f"TCK-{int(digest[:8], 16) % 900000 + 100000}"
    _record(ctx, "create_ticket", args, True)
    return json.dumps({"ticket_id": ticket, "status": "open", "category": category, "priority": priority,
                       "next_step": "A human agent replies by email within 1 business day."})


@function_tool(name_override="lookup_order")
def lookup_order(ctx: RunContextWrapper[SessionContext], order_id: str) -> str:
    """Look up a Kestrel Cycles order by its order number (format KC-12345).

    Args:
        order_id: The order number, for example KC-10482.
    """
    return lookup_order_impl(ctx.context, order_id)


@function_tool(name_override="check_refund_eligibility")
def check_refund_eligibility(
    ctx: RunContextWrapper[SessionContext], order_id: str, sku: str, reason: str
) -> str:
    """Check whether one order line can be returned for a refund.

    Args:
        order_id: The order number, for example KC-10517.
        sku: The SKU of the item on that order.
        reason: One of wrong_size, changed_mind, faulty, damaged, wrong_item, not_received.
    """
    return check_refund_eligibility_impl(ctx.context, order_id, sku, reason)


@function_tool(name_override="search_kb")
def search_kb(ctx: RunContextWrapper[SessionContext], query: str) -> str:
    """Search the Kestrel Cycles help centre. Returns up to 2 matching articles.

    Args:
        query: A short natural-language search query.
    """
    return search_kb_impl(ctx.context, query)


@function_tool(name_override="create_ticket")
def create_ticket(
    ctx: RunContextWrapper[SessionContext], order_id: str, category: str, priority: str, summary: str
) -> str:
    """Open a ticket for the human support team.

    Args:
        order_id: The related order number, for example KC-10482.
        category: carrier_delay, missing_package, damaged_item, refund_request, warranty,
            price_adjustment, account_change, safety or human_escalation.
        priority: low, normal, high or urgent.
        summary: One or two factual sentences describing the issue.
    """
    return create_ticket_impl(ctx.context, order_id, category, priority, summary)


ALL_TOOLS = [lookup_order, check_refund_eligibility, search_kb, create_ticket]

# Provider-neutral registry used by the Gemini custom loop.
TOOL_IMPLS = {
    "lookup_order": lookup_order_impl,
    "check_refund_eligibility": check_refund_eligibility_impl,
    "search_kb": search_kb_impl,
    "create_ticket": create_ticket_impl,
}

TOOL_DECLARATIONS = [
    {
        "name": "lookup_order",
        "description": "Look up a Kestrel Cycles order by its order number (format KC-12345).",
        "parameters": {"type": "object", "properties": {
            "order_id": {"type": "string", "description": "The order number, for example KC-10482."}},
            "required": ["order_id"]},
    },
    {
        "name": "check_refund_eligibility",
        "description": "Check whether one order line can be returned for a refund.",
        "parameters": {"type": "object", "properties": {
            "order_id": {"type": "string", "description": "The order number, for example KC-10517."},
            "sku": {"type": "string", "description": "The SKU of the item on that order."},
            "reason": {"type": "string", "description": "One of wrong_size, changed_mind, faulty, damaged, wrong_item, not_received."}},
            "required": ["order_id", "sku", "reason"]},
    },
    {
        "name": "search_kb",
        "description": "Search the Kestrel Cycles help centre. Returns up to 2 matching articles.",
        "parameters": {"type": "object", "properties": {
            "query": {"type": "string", "description": "A short natural-language search query."}},
            "required": ["query"]},
    },
    {
        "name": "create_ticket",
        "description": "Open a ticket for the human support team.",
        "parameters": {"type": "object", "properties": {
            "order_id": {"type": "string", "description": "The related order number, for example KC-10482."},
            "category": {"type": "string", "description": "carrier_delay, missing_package, damaged_item, refund_request, warranty, price_adjustment, account_change, safety or human_escalation."},
            "priority": {"type": "string", "description": "low, normal, high or urgent."},
            "summary": {"type": "string", "description": "One or two factual sentences describing the issue."}},
            "required": ["order_id", "category", "priority", "summary"]},
    },
]


def run_tool(ctx: SessionContext, name: str, args: dict) -> tuple[str, bool]:
    """Execute a tool by name. Returns (result_json_or_error, ok). Never raises tool errors."""
    fn = TOOL_IMPLS.get(name)
    if fn is None:
        ctx.record_tool(name, args, False, "unknown_tool")
        return json.dumps({"error": f"unknown_tool: {name}"}), False
    try:
        return fn(ctx, **args), True
    except ToolError as e:
        return json.dumps({"error": str(e)}), False
    except TypeError as e:
        ctx.record_tool(name, args, False, "invalid_arguments")
        return json.dumps({"error": f"invalid_arguments: {e}"}), False

