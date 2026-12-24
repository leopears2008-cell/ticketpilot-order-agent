from types import SimpleNamespace

from google.genai import types

import agent
import main
from config import MAX_TOOL_ROUNDS
from tools import TOOL_REGISTRY

TICKET = {"ticket_id": "T1", "subject": "Refund", "body": "Refund please", "order_id": "A124"}


def call(name, **args):
    return types.FunctionCall(name=name, args=args)


def reply(*calls, text=None):
    parts = [types.Part(function_call=c) for c in calls] or [types.Part(text=text)]
    return SimpleNamespace(
        text=text,
        function_calls=list(calls) or None,
        candidates=[SimpleNamespace(content=types.Content(role="model", parts=parts))],
    )


def client_for(replies):
    queue = iter(replies)
    return SimpleNamespace(models=SimpleNamespace(generate_content=lambda **_: next(queue)))


def process(*replies):
    return main.process_ticket(client_for(replies), "mock", TICKET)


def test_one_tool_then_final_reply():
    result = process(reply(call("lookup_order", order_id="A124")), reply(text="Done"))
    assert result.reply == "Done" and result.error is None
    assert [c.name for c in result.calls] == ["lookup_order"]


def test_two_tools_in_one_response():
    result = process(
        reply(call("lookup_order", order_id="A124"), call("check_refund_eligibility", order_id="A124")),
        reply(text="Eligible"),
    )
    assert len(result.calls) == 2 and result.calls[1].result["eligible"]


def test_escalation_is_reported():
    result = process(reply(call("escalate_to_human", reason="unclear")), reply(text="Passed on"))
    assert result.escalated


def test_unknown_and_malformed_tools():
    assert not agent.execute_tool_call(call("delete_order"), TOOL_REGISTRY)["success"]
    assert not agent.execute_tool_call(call("lookup_order", id="A124"), TOOL_REGISTRY)["success"]
    assert not agent.execute_tool_call(call("escalate_to_human", reason=5), TOOL_REGISTRY)["success"]


def test_tool_exception_is_contained():
    def boom(order_id):
        raise RuntimeError("database down")

    result = agent.execute_tool_call(call("x", order_id="A124"), {"x": (boom, {"order_id"})})
    assert result["success"] is False


def test_round_cap_stops_confused_ticket(caplog):
    looping = reply(call("lookup_order", order_id="Z999"))
    result = process(*[looping] * (MAX_TOOL_ROUNDS + 1))
    assert result.error == "round_limit" and result.reply is None
    assert len(result.calls) == MAX_TOOL_ROUNDS
    assert "Maximum tool rounds reached" in caplog.text


def test_one_failure_does_not_stop_the_batch(capsys):
    main.run_all(client_for([reply(text="ok")]), "mock", [TICKET, {**TICKET, "ticket_id": "T2"}])
    out = capsys.readouterr().out
    assert "Succeeded: 1" in out and "Failed: 1 ['T2']" in out
