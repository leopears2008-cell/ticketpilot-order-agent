"""Multi-turn Gemini function-calling loop, shared by the chat and triage modes."""

import json
import logging
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from google import genai
from google.genai import types

from config import MAX_TOOL_CALLS, MAX_TOOL_ROUNDS

logger = logging.getLogger("ticketpilot")

# name -> (function, required argument names)
Registry = dict[str, tuple[Callable[..., Any], set[str]]]


@dataclass
class ToolRecord:
    name: str
    args: dict[str, Any]
    result: dict[str, Any]


@dataclass
class LoopResult:
    answer: str | None = None
    error: str | None = None  # "no_answer", "round_limit" or "call_limit"
    calls: list[ToolRecord] = field(default_factory=list)


def execute_tool_call(call: types.FunctionCall, registry: Registry) -> dict[str, Any]:
    """Safely execute a function requested by Gemini."""
    entry = registry.get(call.name)
    if entry is None:
        return {"success": False, "error": f"Unknown tool: {call.name}"}

    function, expected = entry
    try:
        arguments = dict(call.args or {})
        if set(arguments) != expected or not all(
            isinstance(value, str) for value in arguments.values()
        ):
            return {"success": False, "error": "Invalid tool arguments."}
        return function(**arguments)
    except Exception:
        logger.exception("Tool execution failed: %s", call.name)
        return {"success": False, "error": "The request could not be completed."}


def create_tool_response(call: types.FunctionCall, result: dict[str, Any]) -> types.Part:
    data = {"id": call.id, "name": call.name, "response": result}
    return types.Part(
        function_response=types.FunctionResponse(
            **{key: value for key, value in data.items() if value is not None}
        )
    )


def run_loop(
    client: genai.Client,
    model: str,
    contents: list,
    config: types.GenerateContentConfig,
    registry: Registry,
) -> LoopResult:
    """Call Gemini until it answers without tools or a safety cap is hit.

    Appends every model turn and tool response to `contents`.
    """
    outcome = LoopResult()
    rounds = 0

    while True:
        response = client.models.generate_content(
            model=model, contents=contents, config=config
        )
        if logger.isEnabledFor(logging.DEBUG):
            raw = response.candidates[0].content if response.candidates else response
            logger.debug("Raw API response (round %d): %r", rounds + 1, raw)
        calls = response.function_calls or []

        if not calls:
            if response.text:
                outcome.answer = response.text
                contents.append(response.candidates[0].content)
            else:
                outcome.error = "no_answer"
            return outcome

        if rounds >= MAX_TOOL_ROUNDS:
            logger.warning("Maximum tool rounds reached.")
            outcome.error = "round_limit"
            return outcome

        if len(outcome.calls) + len(calls) > MAX_TOOL_CALLS:
            logger.warning("Maximum tool calls reached.")
            outcome.error = "call_limit"
            return outcome

        if not response.candidates:
            outcome.error = "no_answer"
            return outcome

        # Keep the original model turn (it carries thought signatures)
        contents.append(response.candidates[0].content)
        parts = []
        for call in calls:
            args = dict(call.args or {})
            logger.info("Tool requested: %s | %s", call.name, args)
            result = execute_tool_call(call, registry)
            logger.info("Tool result: %s", json.dumps(result, default=str))
            outcome.calls.append(ToolRecord(call.name, args, result))
            parts.append(create_tool_response(call, result))

        contents.append(types.Content(role="user", parts=parts))
        rounds += 1
