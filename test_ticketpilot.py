from datetime import date
from types import SimpleNamespace

import pytest
from google.genai import types

import ticketpilot as tp


@pytest.fixture(autouse=True)
def clear_tickets():
    tp.ESCALATIONS.clear()


def test_valid_id_is_normalized():
    result = tp.lookup_order_status(" a123 ")
    assert result["found"] and result["product"] == "Laptop"


@pytest.mark.parametrize("bad", ["", "123", "AB12", "A1234", None])
def test_invalid_id(bad):
    assert tp.lookup_order_status(bad)["found"] is False


def test_missing_order():
    assert tp.lookup_order_status("Z999")["error"] == "Order not found."


def test_overdue_rule():
    today = date(2026, 12, 24)
    assert tp.is_overdue(tp.ORDERS["A127"], today)
    assert not tp.is_overdue(tp.ORDERS["A123"], today)
    assert not tp.is_overdue(tp.ORDERS["A124"], today)


def test_escalation_is_not_duplicated():
    first = tp.escalate_to_human("Z999", "missing")
    second = tp.escalate_to_human("z999", "again")
    assert first["ticket_id"] == second["ticket_id"]
    assert len(tp.ESCALATIONS) == 1


def test_delivered_order_is_not_escalated():
    assert tp.escalate_to_human("A124", "x")["success"] is False


def test_bad_tool_calls():
    unknown = types.FunctionCall(name="delete_order", args={})
    extra = types.FunctionCall(name="lookup_order_status", args={"id": "A123"})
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
    call = types.FunctionCall(name="lookup_order_status", args={"order_id": "A123"})
    client = fake_client(reply(call=call), reply("Shipped"), reply("25 Dec"))
    history = []
    assert tp.run_agent(client, "Where is A123?", history=history) == "Shipped"
    assert len(history) == 4  # user, call, result, answer
    assert tp.run_agent(client, "When will it arrive?", history=history) == "25 Dec"
    assert len(history) == 6


def test_debug_logs_raw_response_before_final_answer(caplog):
    call = types.FunctionCall(name="lookup_order_status", args={"order_id": "A123"})
    client = fake_client(reply(call=call), reply("Shipped"))
    with caplog.at_level("DEBUG", logger="ticketpilot"):
        assert tp.run_agent(client, "Where is A123?") == "Shipped"
    raw_logs = [r.message for r in caplog.records if r.message.startswith("Raw API response")]
    assert len(raw_logs) == 2
    assert "function_call" in raw_logs[0]
    assert "lookup_order_status" in raw_logs[0]
    assert "Shipped" in raw_logs[1]
