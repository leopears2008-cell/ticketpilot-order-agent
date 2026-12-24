# TicketPilot – Support Ticket Triage Agent

An AI-powered order-status support assistant built using
Python and Google Gemini function calling.

## Features

- Gemini 3.5 Flash-Lite integration
- Custom Python function calling
- Structured order database
- Multiple order lookups
- Input validation
- Multi-round tool execution
- Safe error handling
- Structured logging
- Automated unit tests
- Environment-based API key security

## Tech Stack

- Python
- Google Gemini API
- Google Gen AI SDK
- Function Calling
- JSON
- python-dotenv
- unittest

## Installation

git clone YOUR_REPOSITORY_URL

cd TicketPilot

pip install -r requirements.txt

## Configuration

Create a .env file:

GEMINI_API_KEY=YOUR_API_KEY

GEMINI_MODEL=gemini-3.5-flash-lite

## Run

python main.py

## Run Tests

python -m unittest -v

## Workflow

1. Customer submits an order question.
2. Gemini identifies the required function.
3. Gemini generates structured function arguments.
4. Python executes the order lookup.
5. The tool returns structured order data.
6. The result is sent back to Gemini.
7. Gemini generates a natural-language response.

## Security

API keys are stored in environment variables.
The .env file is excluded from Git.

## Project

SkillMe AI Engineer Internship
Week 1 – Your First Tool-Calling LLM Call.
