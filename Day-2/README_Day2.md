# Agentic AI — Day 2

## Overview
This notebook expands the **NovaTech Device Repair Lab** assistant using an OpenAI-compatible client interface connected to Groq. It introduces core Python data structures, dictionary queries, booking models, and JSON serialization.

## What you'll work on
- Install and initialize the `openai` Python client configured with Groq base URL and credentials.
- Set up a system prompt containing NovaTech's service offerings and operational rules.
- Maintain a repair service price catalog (`SERVICES`) using Python dictionaries.
- Read catalog values safely with dictionary key lookups and `.get()` fallbacks.
- Represent customer service bookings using structured dictionaries.
- Compute service booking totals based on service fee and device quantity.
- Convert dictionaries to JSON strings (`json.dumps`) and parse JSON back into Python objects (`json.loads`).
- Write reusable calculation helper functions (`get_price`) wrapped with logging decorators.
- Implement multi-turn conversational chat loops with error handling for API connection errors and rate limits.

## Requirements
- Google Colab or Jupyter.
- A Groq API key stored as `GROQ_API_KEY` in Colab Secrets.
- Packages: `openai`.

## How to run
1. Open `AgenticAI_Day2.ipynb` in Google Colab or Jupyter.
2. Run the client initialization and configuration cells.
3. Execute the service catalog, booking dictionary, JSON, and helper function cells in order.
4. Interact with the multi-turn chat assistant.

## Learning outcome
You will understand how an LLM client operates alongside standard Python data structures, JSON serialization, and defensive error-handling logic to manage repair estimates and booking requests.

## Notes
Prices and service categories are illustrative demonstration data. Always check model parameters and provider availability before running in production.
