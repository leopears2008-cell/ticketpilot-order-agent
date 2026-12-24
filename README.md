# 🎫 TicketPilot: Multi-Tool Triage Agent

SkillMe AI Engineer Internship project. Gemini chooses the tools, Python supplies the facts.

## Features
- Four tools and a multi-turn function-calling loop
- Batch triage of 14 fictional tickets, with a summary
- The Week 1 order-status chat still works

## Architecture
```mermaid
flowchart LR
    T[tickets.json] --> M[main.py]
    C[ticketpilot.py chat] --> L
    M --> L[agent.py loop]
    L <--> G[Gemini]
    L --> F[tools.py]
    F --> D[(sample orders)]
```

## Tools
| Tool | Purpose |
|---|---|
| `lookup_order(order_id)` | Order, delivery and payment details |
| `classify_ticket_category(text)` | Keyword rules: billing, shipping, bug, other (not ML) |
| `check_refund_eligibility(order_id)` | Decision with reason |
| `escalate_to_human(reason)` | Demo confirmation, notifies nobody |

**Refund policy (an assumption for this demo):** paid orders that were cancelled, or delivered within 7 days.

## Tool-calling workflow
1. Send the ticket and system prompt to Gemini.
2. Run every function it requests and return the results, keeping the history.
3. Repeat until it replies with text.

## Setup
```bash
pip install -r requirements.txt
cp .env.example .env   # add your GEMINI_API_KEY
python main.py         # triage all tickets
python ticketpilot.py  # Week 1 chat
python -m pytest -q    # offline tests, Gemini mocked
```

## Sample output (format example, not a real model run)
```text
=== T001 ===
Category : billing
Tools    :
  - classify_ticket_category {"text": "..."}
  - lookup_order {"order_id": "A124"}
  - check_refund_eligibility {"order_id": "A124"}
Escalated: no
Reply    : <model's drafted reply>
```

## Safety
- At most 5 tool rounds and 10 tool calls per ticket; hitting a cap marks the ticket failed
- Unknown tools, bad arguments and tool errors are returned to the model, not crashed on
- Every call and result is logged; API key comes from `.env`
- Customer email addresses are not sent to the model

## Classification correction
- **Original result:** T014 ("Do you sell a spare charger?") was classified `billing`.
- **Root cause:** substring matching found `charge` inside `charger`.
- **Change:** whole-word matching; ties now return `other`.
- **Verified:** T014 is now `other` (`tests/test_tools.py`). T014 was added as a probe ticket.

A second case appeared while testing that fix: T001 (a refund that mentions "arrived") tied between billing and shipping and returned `other`. An explicit refund request now takes priority, and the test passes.

## Limitations
- Sample data with a fixed date (24 Dec 2026) for triage
- Keyword rules miss synonyms and other languages
- Live model tool choices have not been verified for triage mode
- No retry for temporary API errors

## Future improvements
Real helpdesk and order database, customer verification, retries, structured JSON output.
