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

| Feature | What it does |
|---|---|
| 🧠 Function calling | Gemini decides which Python tool to run |
| 📦 Multiple orders | Handles several order IDs in one question |
| 🔁 Agent loop | Runs tools over several rounds, with limits |
| 💬 Memory | Understands follow-up questions in a session |
| 🙋 Human escalation | Opens a demo ticket for missing or overdue orders |
| 🛡️ Validation | Checks IDs and tool arguments, handles errors |
| 📝 Logging | Records every tool request and result |

System architecture diagram

flowchart TD
    A["👤 Customer"] --> B["💬 User Query"]
    B --> C["🧠 Gemini AI Model"]
    C --> D{"Function Calling Required?"}
    D -->|Yes| E["🐍 Python Agent"]
    E --> F["Input Validation"]
    F --> G{"Select Tool"}
    G --> H["📦 lookup_order_status"]
    G --> I["🙋 escalate_to_human"]
    H --> J["Sample Order Database"]
    I --> K["Demo Ticket Creation"]
    J --> L["Tool Result"]
    K --> L
    L --> C
    D -->|No| M["Friendly Response"]
    C --> M
    M --> N["👤 Customer"]


## 🔍 How it works

```mermaid
sequenceDiagram
    actor C as Customer
    participant A as TicketPilot
    participant G as Gemini
    participant T as Python tools
    C->>A: Where is order A123?
    A->>G: Question + tool descriptions
    G-->>A: Call lookup_order_status("A123")
    A->>T: Validate and run
    T-->>A: Shipped, Laptop, 2026-12-25
    A->>G: Tool result
    G-->>A: Friendly reply
    A-->>C: Your laptop has shipped
```

The model only **requests** a function. Your Python code **runs** it.

## 🧰 Tools

| Tool | Input | Purpose |
|---|---|---|
| `lookup_order_status` | `order_id` | Status, product, delivery date, overdue flag |
| `escalate_to_human` | `order_id`, `reason` | Ticket for a missing or overdue order |

## 🚀 Quick start

```bash
git clone https://github.com/YOUR_USERNAME/ticketpilot-order-agent.git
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
python ticketpilot.py
```

## 💬 Try these

| Ask | Expected behaviour |
|---|---|
| `Where is order A123?` | Looks up one order |
| `Check A124 and A125` | Looks up both |
| `Where is my order?` | Asks for the order ID |
| `Status of Z999?` | Reports not found and escalates |

## 🧪 Testing

```bash
python -m pytest -q      # offline, no API key needed
python evaluate.py       # live tool-choice check, needs API key
```

## 📁 Project structure

```text
├── ticketpilot.py        # Agent, tools and CLI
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

## 🎓 About

Built for the **SkillMe AI Engineer Internship**, Week 1: *Your First Tool-Calling LLM Call*.
