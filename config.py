"""Shared settings for TicketPilot."""

from datetime import date
from pathlib import Path

DEFAULT_MODEL = "gemini-3.5-flash-lite"
MAX_TOOL_ROUNDS = 5
MAX_TOOL_CALLS = 10
REFUND_WINDOW_DAYS = 7  # sample policy
SAMPLE_TODAY = date(2026, 12, 24)  # fixed so sample results are repeatable
TICKETS_FILE = Path(__file__).with_name("tickets.json")
