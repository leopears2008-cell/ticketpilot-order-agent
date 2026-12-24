"""Sample order data and the Python tools Gemini can request."""

import re
from datetime import date
from typing import Any

ORDER_ID_PATTERN = re.compile(r"^[A-Z]\d{3}$")
REFUND_WINDOW_DAYS = 30  # fictional store policy


def create_order(
    status: str, product: str, delivery: str | None, charges: int = 1, refunded: bool = False
) -> dict[str, Any]:
    return {
        "status": status,
        "product": product,
        "estimated_delivery": delivery,
        "charges": charges,
        "refunded": refunded,
    }


ORDERS = {
    "A123": create_order("Shipped", "Laptop", "2026-12-25"),
    "A124": create_order("Delivered", "Wireless Mouse", "2026-12-20"),
    "A125": create_order("Processing", "Keyboard", "2026-12-28"),
    "A126": create_order("Cancelled", "Headphones", None),
    "A127": create_order("Out for delivery", "Smart Watch", "2026-12-23"),
    "A128": create_order("Shipped", "Monitor", "2026-12-27"),
    "A129": create_order("Delivered", "Speaker", "2026-10-01"),
    "A130": create_order("Delivered", "Desk Lamp", "2026-12-18"),
    "A131": create_order("Processing", "Webcam", "2026-12-29", charges=2),
    "A132": create_order("Cancelled", "Charger", None, refunded=True),
}

# Demo escalation queue (in memory; replace with a real helpdesk)
ESCALATIONS: dict[str, str] = {}


def is_overdue(order: dict[str, Any], today: date | None = None) -> bool:
    delivery = order["estimated_delivery"]
    if delivery is None or order["status"] in {"Delivered", "Cancelled"}:
        return False
    return date.fromisoformat(delivery) < (today or date.today())


def lookup_order(order_id: str) -> dict[str, Any]:
    """Retrieve order information using an order ID such as A123."""
    if not isinstance(order_id, str):
        return {"found": False, "error": "Order ID must be a string."}
    normalized = order_id.strip().upper()
    if not ORDER_ID_PATTERN.fullmatch(normalized):
        return {
            "found": False,
            "order_id": normalized,
            "error": "Invalid order ID format. Expected A123.",
        }
    order = ORDERS.get(normalized)
    if order is None:
        return {"found": False, "order_id": normalized, "error": "Order not found."}
    return {"found": True, "order_id": normalized, **order, "overdue": is_overdue(order)}


def check_refund_eligibility(order_id: str, today: date | None = None) -> dict[str, Any]:
    """Apply the refund policy to a known order."""
    order = lookup_order(order_id)
    if not order["found"]:
        return {"eligible": False, "order_id": order.get("order_id"), "reason": order["error"]}

    status = order["status"]
    if order["refunded"]:
        eligible, reason = False, "This order has already been refunded."
    elif status == "Cancelled":
        eligible, reason = True, "Order was cancelled and has not been refunded."
    elif status != "Delivered":
        eligible, reason = False, f"Order is not delivered yet (status: {status})."
    else:
        delivered = date.fromisoformat(order["estimated_delivery"])
        age = ((today or date.today()) - delivered).days
        eligible = age <= REFUND_WINDOW_DAYS
        reason = f"Delivered {age} days ago; the refund window is {REFUND_WINDOW_DAYS} days."
    return {"eligible": eligible, "order_id": order["order_id"], "reason": reason}


# Plain keyword rules, not machine learning.
CATEGORY_KEYWORDS = {
    "billing": ("refund", "charge", "charges", "charged", "payment", "pay", "invoice", "money"),
    "shipping": ("shipping", "shipment", "delivery", "delivered", "courier", "tracking",
                 "arrive", "arrived", "package", "parcel",
                 "missing order", "never received", "damaged"),
    "bug": ("bug", "crash", "crashes", "error", "login", "log in", "password", "freezes"),
}


def classify_ticket_category(text: str) -> dict[str, Any]:
    """Return billing, shipping, bug or other from keyword matches."""
    lowered = text.lower() if isinstance(text, str) else ""
    scores = {
        category: sum(bool(re.search(rf"\b{re.escape(word)}\b", lowered)) for word in words)
        for category, words in CATEGORY_KEYWORDS.items()
    }
    best = max(scores.values())
    winners = [category for category, score in scores.items() if score == best and best]
    # No match or a tie is ambiguous.
    return {"category": winners[0] if len(winners) == 1 else "other", "scores": scores}


def escalate_to_human(reason: str) -> dict[str, Any]:
    """Queue an unresolved case for a human agent."""
    if not isinstance(reason, str) or not reason.strip():
        return {"success": False, "error": "A reason is required."}
    ticket_id = f"ESC-{len(ESCALATIONS) + 1:03d}"
    ESCALATIONS[ticket_id] = reason.strip()
    return {"success": True, "escalation_id": ticket_id, "reason": reason.strip()}
