from datetime import date
from types import SimpleNamespace

import pytest
from google.genai import types

import main
import ticketpilot as tp
import tools


@pytest.fixture(autouse=True)
def clear_tickets():
    tools.ESCALATIONS.clear()


def test_valid_id_is_normalized():
    result = tools.lookup_order(" a123 ")
    assert result["found"] and result["product"] == "Laptop"


@pytest.mark.parametrize("bad", ["", "123", "AB12", "A1234", None])
def test_invalid_id(bad):
    assert tools.lookup_order(bad)["found"] is False


def test_missing_order():
    assert tools.lookup_order("Z999")["error"] == "Order not found."


def test_overdue_rule():
    today = date(2026, 12, 24)
    assert tools.is_overdue(tools.ORDERS["A127"], today)
    assert not tools.is_overdue(tools.ORDERS["A123"], today)
    assert not tools.is_overdue(tools.ORDERS["A124"], today)


def test_bad_tool_calls():
    unknown = types.FunctionCall(name="delete_order", args={})
    extra = types.FunctionCall(name="lookup_order", args={"id": "A123"})
    assert tp.execute_tool_call(unknown)["success"] is False
    assert tp.execute_tool_call(extra)["success"] is False


def reply(text=None, call=None):
    part = types.Part(function_call=call) if call else types.Part(text=text)
    content = types.Content(role="model", parts=[part])
    return SimpleNamespace(
        text=text,
        function_calls=[call] if call else None,
        candidates=[SimpleNamespace(content=content)],
    )


def fake_client(*replies):
    queue = iter(replies)
    models = SimpleNamespace(generate_content=lambda **_: next(queue))
    return SimpleNamespace(models=models)


def test_agent_loop_and_memory():
    call = types.FunctionCall(name="lookup_order", args={"order_id": "A123"})
    client = fake_client(reply(call=call), reply("Shipped"), reply("25 Dec"))
    history = []
    assert tp.run_agent(client, "Where is A123?", history=history) == "Shipped"
    assert len(history) == 4  # user, call, result, answer
    assert tp.run_agent(client, "When will it arrive?", history=history) == "25 Dec"
    assert len(history) == 6


def test_debug_logs_raw_response_before_final_answer(caplog):
    call = types.FunctionCall(name="lookup_order", args={"order_id": "A123"})
    client = fake_client(reply(call=call), reply("Shipped"))
    with caplog.at_level("DEBUG", logger="ticketpilot"):
        assert tp.run_agent(client, "Where is A123?") == "Shipped"
    raw_logs = [r.message for r in caplog.records if r.message.startswith("Raw API response")]
    assert len(raw_logs) == 2
    assert "function_call" in raw_logs[0]
    assert "lookup_order" in raw_logs[0]
    assert "Shipped" in raw_logs[1]


def call(name, **args):
    return types.FunctionCall(name=name, args=args)


@pytest.mark.parametrize("text, expected", [
    ("I was charged twice", "billing"),
    ("Where is my parcel?", "shipping"),
    ("The app crashes", "bug"),
    ("Do you offer gift wrapping?", "other"),
    ("My order is missing: I never received it", "shipping"),
])
def test_classification(text, expected):
    assert tools.classify_ticket_category(text)["category"] == expected


def test_eligible_refund():
    assert tools.check_refund_eligibility("A124", date(2026, 12, 24))["eligible"]


@pytest.mark.parametrize("order_id", ["A129", "A123", "A132", "Z999"])
def test_ineligible_refund(order_id):
    assert not tools.check_refund_eligibility(order_id, date(2026, 12, 24))["eligible"]


def test_escalation():
    assert tools.escalate_to_human("unclear")["success"]
    assert not tools.escalate_to_human(" ")["success"]


TICKET = {"ticket_id": "T", "subject": "Refund", "body": "Refund please", "order_id": "A124",
          "customer_email": "a@example.com"}


def test_ticket_with_one_tool():
    client = fake_client(reply(call=call("classify_ticket_category", text="x")), reply("Done"))
    result = tp.run_loop(client, [], "m")
    assert result.completed and len(result.calls) == 1


def test_ticket_with_two_tools_and_final_reply():
    client = fake_client(
        reply(call=call("lookup_order", order_id="A124")),
        reply(call=call("check_refund_eligibility", order_id="A124")),
        reply("Eligible"),
    )
    output = main.triage(client, TICKET, "m")
    assert output["ok"] and output["reply"] == "Eligible"
    assert [c["name"] for c in output["calls"]] == ["lookup_order", "check_refund_eligibility"]


def test_refund_without_required_checks_fails():
    assert not main.triage(fake_client(reply("Refunded!")), TICKET, "m")["ok"]


def test_tool_exception(monkeypatch):
    def boom(order_id):
        raise RuntimeError("database down")

    monkeypatch.setitem(tp.TOOL_REGISTRY, "lookup_order", (boom, {"order_id"}))
    assert not tp.execute_tool_call(call("lookup_order", order_id="A123"))["success"]


def test_safety_cap_stops_confusing_ticket():
    looping = SimpleNamespace(requests=0)

    def generate_content(**_):
        looping.requests += 1
        return reply(call=call("lookup_order", order_id="A999"))

    client = SimpleNamespace(models=SimpleNamespace(generate_content=generate_content))
    ticket = main.load_tickets()[-1]
    output = main.triage(client, ticket, "m")
    assert not output["ok"]
    assert len(output["calls"]) == tp.MAX_TOOL_ROUNDS
    assert looping.requests == tp.MAX_TOOL_ROUNDS + 1
