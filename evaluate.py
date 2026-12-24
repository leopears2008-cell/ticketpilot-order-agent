"""Live evaluation: does Gemini pick the right tool calls? Needs GEMINI_API_KEY."""

import ticketpilot as tp

CASES = [
    ("Where is order A123?", {("lookup_order_status", "A123")}),
    ("Check A124 and A125", {("lookup_order_status", "A124"), ("lookup_order_status", "A125")}),
    ("Where is my order?", set()),
    ("Tell me a joke", set()),
    ("Status of Z999?", {("lookup_order_status", "Z999"), ("escalate_to_human", "Z999")}),
]

client, model = tp.create_client()
passed = 0

for question, expected in CASES:
    history = []
    tp.run_agent(client, question, model, history)
    actual = {
        (part.function_call.name, str(part.function_call.args.get("order_id", "")).upper())
        for content in history
        for part in content.parts or []
        if part.function_call
    }
    passed += actual == expected
    print("PASS" if actual == expected else "FAIL", question, actual)

print(f"{passed}/{len(CASES)} passed")
