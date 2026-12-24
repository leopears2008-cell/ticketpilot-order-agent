<div align="center">

# 🎫 TicketPilot

### Support Ticket Triage Agent

**Ask about an order in plain English. Gemini picks the tool, Python fetches the facts.**

![Python](https://img.shields.io/badge/Python-3.10+-3776AB?logo=python&logoColor=white)
![Gemini](https://img.shields.io/badge/Gemini-3.5%20Flash--Lite-8E75B2?logo=googlegemini&logoColor=white)
![Tests](https://img.shields.io/badge/Tests-pytest-0A9EDC?logo=pytest&logoColor=white)

[Features](#-features) • [How it works](#-how-it-works) • [Quick start](#-quick-start) • [Testing](#-testing)

</div>

---

## 💡 The idea

A language model does not know your order data, and it should never guess it. TicketPilot lets Gemini **understand the question** and lets Python **supply the answer**.

## ✨ Features

- Gemini function calling with four Python tools.
- Multi-turn loop with multiple calls per response and conversation history.
- Batch triage of 15 fictional tickets with category, tools, reply and summary.
- Human escalation, argument validation, retries for temporary API errors and logging.

## 🔍 How it works

```mermaid
flowchart TD
    M[main.py: tickets.json] --> L[ticketpilot.py: run_loop]
    C[Chat CLI] --> L
    P[prompts.py] --> L
    L -->|history + tool declarations| G[Gemini]
    G -->|function calls| T[tools.py]
    T -->|function responses| L
    G -->|final text| R[Result and summary]
```

1. Send the ticket, system prompt and tool declarations to Gemini.
2. Run every requested function and append the results to the history.
3. Repeat until Gemini returns text, or stop at a limit and flag the ticket.

The model only **requests** a function. Python **runs** it.

## 🧰 Tools

| Tool | Input | Purpose |
|---|---|---|
| `lookup_order` | `order_id` | Status, product, date, charges, overdue flag |
| `classify_ticket_category` | `text` | Keyword rules: billing, shipping, bug or other (not machine learning) |
| `check_refund_eligibility` | `order_id` | Eligibility and reason |
| `escalate_to_human` | `reason` | Queue a case for a person |

Refund policy (fictional): cancelled and not yet refunded, or delivered within 30 days.

## 🛡️ Safety mechanisms

- At most 5 tool rounds and 10 tool calls per ticket.
- Unknown tools, bad arguments and tool exceptions return errors to the model.
- Unfinished tickets are reported as failed, never as successful.
- A ticket mentioning "refund" with an order ID fails if the order or refund check was skipped.
- One failing ticket does not stop the batch.

## 🔧 Classification correction

- **Original result:** T-007 ("Missing order") was classified `other`; expected `shipping`.
- **Root cause:** no shipping keyword covered missing or never-received orders.
- **Change:** added "missing order", "never received" and "damaged" (and "charges" for billing).
- **Verified:** rerunning the classifier on T-007 returns `shipping`.

## 🚀 Quick start

```bash
git clone https://github.com/leopears2008-cell/ticketpilot-order-agent.git
cd ticketpilot-order-agent
pip install -r requirements.txt
```

Create a `.env` file:

```env
GEMINI_API_KEY=your_api_key
GEMINI_MODEL=gemini-3.5-flash-lite
```

Run it:

```bash
python main.py              # all sample tickets
python main.py T-001 T-004  # selected tickets
python ticketpilot.py       # interactive chat
```

Run with raw API response logging (shows the tool-call step before the final answer):

```bash
python ticketpilot.py --debug
```

## 🖨️ Output format

Illustrative layout, not a recorded model run:

```text
T-001 | category: billing
Tools called:
  - lookup_order {"order_id": "A124"}
  - check_refund_eligibility {"order_id": "A124"}
Escalated: no
Reply:
<Gemini's reply>
```

## 🧪 Testing

```bash
python -m pytest -q      # offline, no API key needed
python evaluate.py       # live tool-choice check, needs API key
```

## 📁 Project structure

```text
├── main.py               # Batch triage
├── ticketpilot.py        # Agent loop and chat CLI
├── tools.py              # Tools and sample orders
├── prompts.py            # System prompt
├── tickets.json          # Sample tickets
├── test_ticketpilot.py   # Offline tests
├── evaluate.py           # Live evaluation
├── requirements.txt
├── .env.example
├── .gitignore
└── README.md
```

## 🔒 Security

The API key is read from environment variables, and `.env` is excluded from Git.

## ⚠️ Limitations

- Orders are sample data held in code.
- Escalation tickets live in memory, so no real person is notified.
- Anyone with an order ID can view it. A real system needs customer verification.

## 🔮 Future improvements

- Verify that the customer owns the order.
- Real order database and helpdesk integration.
- Structured JSON output.

## 🎓 About

Built for the **SkillMe AI Engineer Internship**, Week 1 project upgraded to a multi-tool triage agent.
