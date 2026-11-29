# Agentic AI — Day 4

## Overview
This notebook introduces tool-calling agents for **NovaTech Device Repair Lab**. The agent dynamically determines when and how to invoke structured Python tools to fetch service pricing, check business hours, and record service bookings.

## What you'll work on
- Install dependencies: `langchain`, `langchain-groq`, `gspread`, `pydantic`.
- Define repair catalog pricing (`SERVICES`) and weekly store hours (`HOURS`).
- Use Pydantic's `BaseModel` and `Field` to define a strongly-typed schema for `Booking`.
- Expose Python functions as LangChain tools with the `@tool` decorator:
  - `get_price(service, qty)`: Computes exact total repair pricing.
  - `is_open(day)`: Returns lab operating hours for any day of the week.
  - `log_booking(name, service, qty, date, express)`: Persists confirmed repair bookings.
- Create an agent with `create_agent` instructed to utilize tools for factual queries.
- Inspect the agent's internal reasoning and tool execution traces using `pretty_print()`.

## Requirements
- Google Colab or Jupyter.
- A Groq API key stored as `GROQ_API_KEY` in Colab Secrets.
- Packages: `langchain`, `langchain-groq`, `pydantic`, `gspread` (optional for Google Sheets sync).

## How to run
1. Open `AgenticAI_Day4.ipynb` in Google Colab or Jupyter.
2. Run the dependency installation and credentials configuration cells.
3. Define the Pydantic schemas and `@tool` functions.
4. Initialize the agent and test multi-turn questions requiring tool execution.
5. Inspect message history to view tool calls and outputs.

## Learning outcome
You will learn how to design type-safe tools, provide clear docstrings for LLM tool selection, bind tools to an agent, and inspect tool-calling execution loops.

## Notes
The agent uses simulated data and local logging when running outside Google Colab or when Google Sheets credentials are not active.
