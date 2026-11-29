# Agentic AI — Day 5

## Overview
This notebook equips the **NovaTech Device Repair Lab** assistant with vector-based FAQ retrieval (RAG) and conversational memory using ChromaDB and LangGraph checkpointers.

## What you'll work on
- Set up an embedded vector database with `chromadb`.
- Populate a comprehensive knowledge base of NovaTech policies (warranty coverage, turnaround time, data privacy, doorstep pickup, diagnostic fees, parts quality, payment methods, cancellation).
- Implement a `search_faq` tool to retrieve semantic search matches from the ChromaDB collection.
- Integrate conversational memory using LangGraph's `InMemorySaver` checkpointer.
- Combine catalog tools (`get_price`, `is_open`, `log_booking`) with the retrieval tool (`search_faq`).
- Conduct multi-turn conversations across persistent threads to test combined RAG retrieval and state retention.

## Requirements
- Google Colab or Jupyter.
- A Groq API key stored as `GROQ_API_KEY` in Colab Secrets.
- Packages: `chromadb`, `langchain`, `langchain-groq`, `langgraph`.

## How to run
1. Open `AgenticAI_Day5.ipynb` in Google Colab or Jupyter.
2. Run the ChromaDB and FAQ initialization cells.
3. Define the `search_faq` tool and initialize the checkpointer-enabled agent.
4. Execute test conversations across thread IDs to verify context retention and accurate FAQ retrieval.

## Learning outcome
You will learn how to augment an agent with vector search (Retrieval-Augmented Generation) for detailed policies, and attach checkpointers to maintain multi-turn context per customer thread.

## Notes
The in-memory checkpointer retains thread history during the active runtime session. For persistent multi-user environments, database checkpointers (e.g. Postgres / SQLite) can be substituted.
