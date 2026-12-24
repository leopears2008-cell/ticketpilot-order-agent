"""Triage every ticket in tickets.json: python main.py"""

import json
import logging
from collections import Counter
from dataclasses import dataclass
from typing import Any

from google import genai
from google.genai import types

import agent
from config import SAMPLE_TODAY, TICKETS_FILE
from prompts import SYSTEM_PROMPT
from ticketpilot import create_client
from tools import TOOL_REGISTRY, TOOLS

logger = logging.getLogger("ticketpilot")


@dataclass
class TicketResult:
    ticket_id: str
    category: str
    calls: list[agent.ToolRecord]
    reply: str | None
    error: str | None

    @property
    def escalated(self) -> bool:
        return any(
            c.name == "escalate_to_human" and c.result.get("success") for c in self.calls
        )


def process_ticket(client: genai.Client, model: str, ticket: dict[str, Any]) -> TicketResult:
    """Triage one ticket with a fresh conversation."""
    config = types.GenerateContentConfig(
        system_instruction=f"{SYSTEM_PROMPT}\nToday's date is {SAMPLE_TODAY}.",
        tools=TOOLS,
        thinking_config=types.ThinkingConfig(thinking_level="low"),
    )
    visible = {key: ticket[key] for key in ("ticket_id", "subject", "body", "order_id")}
    contents = [
        types.Content(role="user", parts=[types.Part.from_text(text=json.dumps(visible))])
    ]
    outcome = agent.run_loop(client, model, contents, config, TOOL_REGISTRY)
    category = next(
        (
            c.result["category"]
            for c in outcome.calls
            if c.name == "classify_ticket_category" and "category" in c.result
        ),
        "not classified",
    )
    return TicketResult(
        ticket["ticket_id"], category, outcome.calls, outcome.answer, outcome.error
    )


def format_result(result: TicketResult) -> str:
    lines = [f"\n=== {result.ticket_id} ===", f"Category : {result.category}", "Tools    :"]
    lines += [f"  - {c.name} {json.dumps(c.args)}" for c in result.calls] or ["  none"]
    lines.append(f"Escalated: {'yes' if result.escalated else 'no'}")
    if result.error:
        lines.append(f"FAILED   : {result.error} (needs manual review)")
    else:
        lines.append(f"Reply    : {result.reply}")
    return "\n".join(lines)


def run_all(client: genai.Client, model: str, tickets: list[dict[str, Any]]) -> None:
    usage: Counter[str] = Counter()
    succeeded, failed, escalations = 0, [], 0

    for ticket in tickets:
        try:
            result = process_ticket(client, model, ticket)
        except Exception:
            logger.exception("Ticket %s failed", ticket.get("ticket_id"))
            failed.append(ticket.get("ticket_id"))
            continue
        print(format_result(result))
        usage.update(c.name for c in result.calls)
        escalations += result.escalated
        if result.error:
            failed.append(result.ticket_id)
        else:
            succeeded += 1

    print(f"\n=== SUMMARY ===\nSucceeded: {succeeded}\nFailed: {len(failed)} {failed}")
    print(f"Escalations: {escalations}\nTool usage: {dict(usage)}")


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s | %(message)s")
    try:
        client, model = create_client()
    except ValueError as exc:
        raise SystemExit(str(exc)) from exc
    run_all(client, model, json.loads(TICKETS_FILE.read_text(encoding="utf-8")))


if __name__ == "__main__":
    main()
