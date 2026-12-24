"""
TicketPilot - AI-Powered Order Status Support Agent
SkillMe AI Engineer Internship - Multi-Tool Triage Agent

Features:
- Gemini function calling
- Structured order lookup
- Input validation
- Multiple tool calls and multi-round agent loop
- Conversation memory
- Human escalation for missing or overdue orders
- Safe error handling and logging
"""

import json
import logging
import os
import sys
import time
from dataclasses import dataclass, field
from datetime import date
from typing import Any

from dotenv import load_dotenv
from google import genai
from google.genai import errors, types

from prompts import SYSTEM_INSTRUCTION
from tools import (
    check_refund_eligibility,
    classify_ticket_category,
    escalate_to_human,
    lookup_order,
)

# =====================================================
# 1. CONFIGURATION
# =====================================================

DEFAULT_MODEL = "gemini-3.5-flash-lite"
MAX_TOOL_ROUNDS = 5
MAX_TOOL_CALLS = 10
MAX_API_ATTEMPTS = 3
RETRY_CODES = {429, 500, 503}

logger = logging.getLogger("ticketpilot")

# =====================================================
# 4. TOOL SCHEMAS AND REGISTRY
# =====================================================


def declare(name: str, description: str, fields: dict[str, str]) -> types.FunctionDeclaration:
    return types.FunctionDeclaration(
        name=name,
        description=description,
        parameters=types.Schema(
            type=types.Type.OBJECT,
            properties={
                key: types.Schema(type=types.Type.STRING, description=text)
                for key, text in fields.items()
            },
            required=list(fields),
        ),
    )


ID_HELP = "One letter followed by three digits, e.g. A123."

TOOLS = [
    types.Tool(
        function_declarations=[
            declare("lookup_order", "Get an order's status, product, delivery date and charge count.",
                    {"order_id": ID_HELP}),
            declare("classify_ticket_category",
                    "Keyword classifier returning billing, shipping, bug or other.",
                    {"text": "The ticket subject and body."}),
            declare("check_refund_eligibility",
                    "Check whether an order can be refunded, and why. Needed for refund requests.",
                    {"order_id": ID_HELP}),
            declare("escalate_to_human",
                    "Hand an unresolved, risky or unclear case to a human agent.",
                    {"reason": "Short reason, including the order ID if known."}),
        ]
    )
]

# name -> (function, expected argument names)
TOOL_REGISTRY = {
    "lookup_order": (lookup_order, {"order_id"}),
    "classify_ticket_category": (classify_ticket_category, {"text"}),
    "check_refund_eligibility": (check_refund_eligibility, {"order_id"}),
    "escalate_to_human": (escalate_to_human, {"reason"}),
}

# =====================================================
# 5. TOOL EXECUTION
# =====================================================


def execute_tool_call(call: types.FunctionCall) -> dict[str, Any]:
    """Safely execute a function requested by Gemini."""
    entry = TOOL_REGISTRY.get(call.name)

    if entry is None:
        return {"success": False, "error": f"Unknown tool: {call.name}"}

    function, expected = entry

    try:
        arguments = dict(call.args or {})
        if set(arguments) != expected:
            return {"success": False, "error": "Invalid tool arguments."}
        return function(**arguments)
    except Exception:
        logger.exception("Tool execution failed")
        return {"success": False, "error": "The request could not be completed."}


def create_tool_response(call: types.FunctionCall, result: dict[str, Any]) -> types.Part:
    data = {"id": call.id, "name": call.name, "response": result}
    return types.Part(
        function_response=types.FunctionResponse(
            **{key: value for key, value in data.items() if value is not None}
        )
    )


# =====================================================
# 6. AGENT LOOP
# =====================================================


@dataclass
class AgentResult:
    reply: str
    completed: bool = False
    calls: list[dict[str, Any]] = field(default_factory=list)  # name, args, result


def generate(client: genai.Client, **request: Any) -> Any:
    """Call Gemini, retrying temporary API errors."""
    for attempt in range(1, MAX_API_ATTEMPTS + 1):
        try:
            return client.models.generate_content(**request)
        except errors.APIError as exc:
            if exc.code not in RETRY_CODES or attempt == MAX_API_ATTEMPTS:
                raise
            logger.warning("Temporary API error %s; retrying.", exc.code)
            time.sleep(10 * attempt)


def run_loop(client: genai.Client, contents: list, model: str) -> AgentResult:
    """Run function calling until Gemini gives a final answer or hits a limit."""
    config = types.GenerateContentConfig(
        system_instruction=f"{SYSTEM_INSTRUCTION}\nToday's date is {date.today()}.",
        tools=TOOLS,
        thinking_config=types.ThinkingConfig(thinking_level="low"),
    )
    result = AgentResult(reply="")
    tool_rounds = 0

    while True:
        response = generate(client, model=model, contents=contents, config=config)
        if logger.isEnabledFor(logging.DEBUG):
            raw_content = response.candidates[0].content if response.candidates else response
            logger.debug("Raw API response (round %d): %r", tool_rounds + 1, raw_content)
        calls = response.function_calls or []

        if not calls:
            if not response.text:
                result.reply = "Sorry, I could not generate a response."
                return result
            contents.append(response.candidates[0].content)
            result.reply, result.completed = response.text, True
            return result

        if tool_rounds >= MAX_TOOL_ROUNDS:
            logger.warning("Maximum tool rounds reached.")
            result.reply = "I could not complete your request within the allowed tool-call limit."
            return result

        if len(result.calls) + len(calls) > MAX_TOOL_CALLS:
            logger.warning("Maximum tool calls reached.")
            result.reply = "Your request requires too many lookups. Please try with fewer order IDs."
            return result

        # Keep the original model turn (it carries thought signatures)
        contents.append(response.candidates[0].content)
        tool_responses = []
        for call in calls:
            args = dict(call.args or {})
            logger.info("Tool requested: %s | %s", call.name, args)
            output = execute_tool_call(call)
            logger.info("Tool result: %s", json.dumps(output))
            result.calls.append({"name": call.name, "args": args, "result": output})
            tool_responses.append(create_tool_response(call, output))

        contents.append(types.Content(role="user", parts=tool_responses))
        tool_rounds += 1


def user_content(text: str) -> types.Content:
    return types.Content(role="user", parts=[types.Part.from_text(text=text)])


def run_agent(
    client: genai.Client,
    user_message: str,
    model: str = DEFAULT_MODEL,
    history: list | None = None,
) -> str:
    """Chat interface: answer one message and remember successful turns."""
    if not isinstance(user_message, str) or not user_message.strip():
        return "Please enter a valid order-related question."

    contents = list(history or []) + [user_content(user_message)]
    result = run_loop(client, contents, model)
    if result.completed and history is not None:
        history[:] = contents
    return result.reply


# =====================================================
# 7. COMMAND LINE APPLICATION
# =====================================================


def create_client() -> tuple[genai.Client, str]:
    load_dotenv()
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise ValueError("GEMINI_API_KEY missing. Add it to your .env file.")
    return genai.Client(api_key=api_key), os.getenv("GEMINI_MODEL", DEFAULT_MODEL)


def main():
    debug = "--debug" in sys.argv[1:]
    logging.basicConfig(
        level=logging.DEBUG if debug else logging.INFO,
        format="%(asctime)s | %(levelname)s | %(message)s",
    )

    try:
        client, model = create_client()
    except ValueError as exc:
        sys.exit(str(exc))

    print("TICKETPILOT SUPPORT AGENT\nModel:", model)
    print("Type 'exit' to close the application.")
    history: list = []

    while True:
        try:
            question = input("\nYou: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nTicketPilot: Goodbye!")
            break

        if question.lower() in {"exit", "quit"}:
            print("\nTicketPilot: Goodbye!")
            break

        try:
            print("\nTicketPilot:", run_agent(client, question, model, history))
        except errors.APIError as exc:
            logger.error("Gemini API error: %s", exc)
            print("\nTicketPilot: The AI service could not process your request.")
        except Exception:
            logger.exception("Unexpected application error")
            print("\nTicketPilot: Something went wrong. Please try again.")


if __name__ == "__main__":
    main()
