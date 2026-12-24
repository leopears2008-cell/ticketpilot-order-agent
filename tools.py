"""Triage tools and their Gemini declarations."""

import re
from datetime import date
from typing import Any

from google.genai import types

from config import REFUND_WINDOW_DAYS, SAMPLE_TODAY
from ticketpilot import ORDERS, declare, is_overdue, lookup_order_status

# order_id -> (payment status, number of charges, amount in INR)
PAYMENTS = {
    "A123": ("paid", 1, 55000),
    "A124": ("paid", 1, 799),
    "A125": ("paid", 2, 1499),
    "A126": ("paid", 1, 2499),
    "A127": ("paid", 1, 3999),
    "A128": ("paid", 1, 12999),
    "A129": ("paid", 1, 8999),
    "A130": ("failed", 0, 2199),
}

KEYWORDS = {
    "billing": ["refunds?", "charged", "charges?", "payments?", "invoice", "money"],
    "shipping": ["delivery", "shipping", "shipped", "parcel", "package", "arrived?", "courier"],
    "bug": ["bug", "crash(es|ed|ing)?", "error", "freezes", "login", "log in", "password"],
}


def classify_ticket_category(text: str) -> str:
    """Keyword rules (not machine learning): billing, shipping, bug or other.

    Whole words only. A refund request is billing; otherwise no match or a tie returns "other".
    """
    lowered = text.lower()
    if re.search(r"\brefunds?\b", lowered):  # an explicit refund request wins
        return "billing"
    scores = {
        category: sum(bool(re.search(rf"\b(?:{word})\b", lowered)) for word in words)
        for category, words in KEYWORDS.items()
    }
    best = max(scores.values())
    winners = [category for category, score in scores.items() if score == best]
    return winners[0] if best and len(winners) == 1 else "other"


def lookup_order(order_id: str) -> dict[str, Any]:
    """Order details plus payment information."""
    result = lookup_order_status(order_id)
    if not result["found"]:
        return result
    key = result["order_id"]
    result["overdue"] = is_overdue(ORDERS[key], SAMPLE_TODAY)
    if key in PAYMENTS:
        status, charges, amount = PAYMENTS[key]
        result.update(payment_status=status, charges=charges, amount_inr=amount)
    return result


def check_refund_eligibility(order_id: str, today: date = SAMPLE_TODAY) -> dict[str, Any]:
    """Apply the sample refund policy and explain the decision."""
    order = lookup_order(order_id)
    if not order["found"]:
        return {"eligible": False, "order_id": order.get("order_id"), "reason": order["error"]}

    def decision(eligible: bool, reason: str) -> dict[str, Any]:
        return {"eligible": eligible, "order_id": order["order_id"], "reason": reason}

    if order.get("payment_status") != "paid":
        return decision(False, "No successful payment is recorded.")
    if order["status"] == "Cancelled":
        return decision(True, "The paid order was cancelled.")
    if order["status"] != "Delivered":
        return decision(False, f"Order status is {order['status']}; it is not delivered or cancelled.")
    days = (today - date.fromisoformat(order["estimated_delivery"])).days
    if 0 <= days <= REFUND_WINDOW_DAYS:
        return decision(True, f"Delivered {days} days ago, within {REFUND_WINDOW_DAYS} days.")
    return decision(False, f"Outside the {REFUND_WINDOW_DAYS}-day refund window.")


def escalate_to_human(reason: str) -> dict[str, Any]:
    """Demo escalation: confirms the request, notifies nobody."""
    if not reason.strip():
        return {"success": False, "error": "A reason is required."}
    return {"success": True, "escalated": True, "reason": reason.strip()}


TOOLS = [
    types.Tool(
        function_declarations=[
            declare(
                "lookup_order",
                "Get order status, delivery date and payment details.",
                {"order_id": "One letter and three digits, e.g. A123."},
            ),
            declare(
                "classify_ticket_category",
                "Suggest a category (billing, shipping, bug, other) using keyword rules.",
                {"text": "The ticket subject and body."},
            ),
            declare(
                "check_refund_eligibility",
                "Check whether an order can be refunded, with the reason.",
                {"order_id": "One letter and three digits, e.g. A123."},
            ),
            declare(
                "escalate_to_human",
                "Hand an unresolved, unclear or complex ticket to a human.",
                {"reason": "Short reason for escalation."},
            ),
        ]
    )
]

TOOL_REGISTRY = {
    "lookup_order": (lookup_order, {"order_id"}),
    "classify_ticket_category": (
        lambda text: {"category": classify_ticket_category(text)},
        {"text"},
    ),
    "check_refund_eligibility": (check_refund_eligibility, {"order_id"}),
    "escalate_to_human": (escalate_to_human, {"reason"}),
}
