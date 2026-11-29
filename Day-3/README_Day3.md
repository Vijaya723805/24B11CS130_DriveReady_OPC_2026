# Agentic AI — Day 3

## Overview
This notebook demonstrates building a structured repair assistant chain for **NovaTech Device Repair Lab** using LangChain's expression language (LCEL), prompt templates, and conversational memory, followed by automated CSV-based response evaluation.

## What you'll work on
- Install and configure `langchain` and `langchain-groq`.
- Initialize a `ChatGroq` language model.
- Construct a `ChatPromptTemplate` incorporating system instructions, a `MessagesPlaceholder` for conversation history, and user input variables.
- Use `StrOutputParser` to parse and clean raw model outputs into formatted strings.
- Compose and invoke a runnable chain with dynamic conversation history.
- Implement an evaluation harness `run_tests()` that iterates over a test suite in `test.csv` to verify required keywords and accuracy.

## Requirements
- Google Colab or Jupyter.
- A Groq API key saved as `GROQ_API_KEY` in Colab Secrets.
- Packages: `langchain`, `langchain-groq`.
- Test suite file: `test.csv` (located at `Day-3/test.csv`, or uploaded to `/content/test.csv` in Colab).

## How to run
1. Open `AgenticAI_Day3.ipynb` in Google Colab or Jupyter.
2. Run the environment and package setup cells.
3. Build and execute the LangChain pipeline cells.
4. Test interactive questions to observe conversation context retention.
5. Upload or locate `test.csv` and run `run_tests()` to evaluate prompt adherence across test cases.

## Learning outcome
You will master composing LCEL chains with prompt templates and memory placeholders, along with creating lightweight evaluation suites to benchmark LLM outputs against required facts.

## Notes
The `test.csv` suite tests key repair policies (warranty duration, battery pricing, screen pricing, diagnostics). You can add additional rows to test more scenarios.
