import json

import pytest

import tools
from config import TICKETS_FILE

EXPECTED = dict(zip(
    [f"T{i:03}" for i in range(1, 15)],
    ["billing"] * 3 + ["shipping"] * 2 + ["billing"] * 2 + ["bug"] * 2
    + ["shipping"] * 2 + ["other"] * 3,
))


@pytest.mark.parametrize("ticket", json.loads(TICKETS_FILE.read_text()), ids=lambda t: t["ticket_id"])
def test_sample_ticket_categories(ticket):
    text = f"{ticket['subject']} {ticket['body']}"
    assert tools.classify_ticket_category(text) == EXPECTED[ticket["ticket_id"]]


def test_tie_is_other():
    assert tools.classify_ticket_category("payment and delivery") == "other"


def test_order_lookup():
    assert tools.lookup_order("a125")["charges"] == 2
    assert tools.lookup_order("Z999")["found"] is False
    assert tools.lookup_order("bad")["found"] is False


@pytest.mark.parametrize(
    "order_id, eligible",
    [("A124", True), ("A126", True), ("A129", False), ("A123", False), ("A130", False), ("Z999", False)],
)
def test_refund_eligibility(order_id, eligible):
    result = tools.check_refund_eligibility(order_id)
    assert result["eligible"] is eligible and result["reason"]
