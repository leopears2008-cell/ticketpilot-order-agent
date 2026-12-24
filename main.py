"""Triage every ticket in tickets.json and print a summary."""

import json
import logging
import sys
from collections import Counter
from pathlib import Path
from typing import Any

import ticketpilot as tp
from tools import classify_ticket_category

TICKETS_FILE = Path(__file__).with_name("tickets.json")


def load_tickets(path: Path = TICKETS_FILE) -> list[dict[str, Any]]:
    return json.loads(path.read_text(encoding="utf-8"))


def triage(client: Any, ticket: dict[str, Any], model: str) -> dict[str, Any]:
    """Process one ticket with a fresh conversation."""
    text = f"{ticket['subject']} {ticket['body']}"
    result = tp.run_loop(client, [tp.user_content(json.dumps(ticket))], model)
    used = {c["name"] for c in result.calls}
    category = next(
        (c["result"]["category"] for c in reversed(result.calls)
         if c["name"] == "classify_ticket_category" and "category" in c["result"]),
        classify_ticket_category(text)["category"],
    )
    ok, problem = result.completed, "" if result.completed else "Agent did not finish."

    # The refund rule is enforced here as well as in the prompt.
    if ok and "refund" in text.lower() and ticket.get("order_id"):
        missing = {"lookup_order", "check_refund_eligibility"} - used
        if missing:
            ok, problem = False, f"Refund checks skipped: {', '.join(sorted(missing))}"

    return {
        "ticket_id": ticket["ticket_id"],
        "category": category,
        "calls": result.calls,
        "reply": result.reply,
        "escalated": any(
            c["name"] == "escalate_to_human" and c["result"].get("success") for c in result.calls
        ),
        "ok": ok,
        "problem": problem,
    }


def print_result(output: dict[str, Any]) -> None:
    print(f"\n{'=' * 60}\n{output['ticket_id']} | category: {output['category']}")
    print("Tools called:" if output["calls"] else "Tools called: none")
    for c in output["calls"]:
        print(f"  - {c['name']} {json.dumps(c['args'])}")
    print(f"Escalated: {'yes' if output['escalated'] else 'no'}")
    if output["ok"]:
        print(f"Reply:\n{output['reply']}")
    else:
        print(f"NEEDS REVIEW: {output['problem']}\nUnverified reply: {output['reply']}")


def run(client: Any, model: str, tickets: list[dict[str, Any]]) -> None:
    succeeded, failed, escalations, usage = [], [], 0, Counter()
    for ticket in tickets:
        ticket_id = ticket.get("ticket_id", "?")
        try:
            output = triage(client, ticket, model)
        except Exception:
            tp.logger.exception("Ticket %s failed", ticket_id)
            failed.append(ticket_id)
            continue
        print_result(output)
        (succeeded if output["ok"] else failed).append(ticket_id)
        escalations += output["escalated"]
        usage.update(c["name"] for c in output["calls"])

    print(f"\n{'=' * 60}\nSUMMARY")
    print(f"Successful: {len(succeeded)} | Failed: {len(failed)} {failed}")
    print(f"Escalations: {escalations}")
    for name, count in usage.most_common():
        print(f"  {name}: {count}")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s | %(message)s")
    try:
        client, model = tp.create_client()
    except ValueError as exc:
        sys.exit(str(exc))
    wanted = set(sys.argv[1:])
    run(client, model, [t for t in load_tickets() if not wanted or t["ticket_id"] in wanted])
