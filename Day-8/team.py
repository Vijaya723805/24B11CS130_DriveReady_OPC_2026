import json
import logging
from typing import Literal
from typing_extensions import TypedDict
from pydantic import BaseModel, Field
from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import InMemorySaver
from tools import llm
from agents import sales, marketing, owner_approval, operations, decline

log = logging.getLogger("team")


# ---------------------------------------------------------------------
# Shared-State Contract (Read/Write Ownership)
# ---------------------------------------------------------------------
class TeamState(TypedDict, total=False):
    message: str      # written by: app.py          | read by: supervisor, sales, marketing
    reply: str        # written by: agents          | read by: app.py (sent to customer/owner)
    order: dict       # written by: sales ONLY      | read by: owner_approval, operations
    approved: bool    # written by: owner_approval  | read by: supervisor, after_approval
    invoice: str      # written by: operations ONLY | read by: app.py
    post: str         # written by: marketing ONLY  | read by: owner (via reply)
    done: list        # written by: each agent      | read by: supervisor
    next: str         # written by: supervisor ONLY | read by: route edge


class Decision(BaseModel):
    next: Literal["marketing", "sales", "operations", "FINISH"]
    reason: str = Field(description="One short reason")


SUPERVISOR_PROMPT = """You manage the NovaTech Device Repair Lab team. Choose who works next.
- marketing: the OWNER asks for a post, offer or promotion text (messages starting "Owner:").
- sales: a CUSTOMER asks a question or wants to book a repair.
- operations: a complete order exists (has_order is true) and hasn't been processed.
- FINISH: the request has been fully handled.
Each worker acts at most once per request."""


decider = llm.with_structured_output(Decision) if llm is not None else None


def _offline_decide(summary: dict) -> Decision:
    """Fallback supervisor decision mimicking LLM structured output."""
    msg = summary["message"].strip().lower()
    done = summary["done"]
    has_order = summary["has_order"]

    if msg.startswith("owner:") and "marketing" not in done:
        return Decision(next="marketing", reason="owner requested a promotional post")
    if has_order and "operations" not in done:
        return Decision(next="operations", reason="complete booking ready for approval and operations")
    if not done:
        return Decision(next="sales", reason="customer inquiry or booking intake")
    return Decision(next="FINISH", reason="request handled")


def supervisor(state: TeamState) -> dict:
    """Supervisor hub: checks code rules first, then uses structured judgement."""
    done = state.get("done", [])
    if "approved" in state:
        nxt, why = "FINISH", "order handled"
    elif "marketing" in done:
        nxt, why = "FINISH", "post drafted"
    elif "sales" in done and not state.get("order"):
        nxt, why = "FINISH", "customer answered"
    else:
        summary = {
            "message": state["message"],
            "done": done,
            "has_order": "order" in state,
        }
        if decider is not None:
            d = decider.invoke([("system", SUPERVISOR_PROMPT), ("human", json.dumps(summary))])
        else:
            d = _offline_decide(summary)
        nxt, why = d.next, d.reason

    log.info("supervisor -> %s (%s)", nxt, why)
    return {"next": nxt}


def route(state: TeamState) -> str:
    return state["next"]


def after_approval(state: TeamState) -> str:
    return "operations" if state["approved"] else "decline"


# ---------------------------------------------------------------------
# Build and Compile Supervisor Graph
# ---------------------------------------------------------------------
builder = StateGraph(TeamState)
for name, fn in [
    ("supervisor", supervisor),
    ("sales", sales),
    ("marketing", marketing),
    ("owner_approval", owner_approval),
    ("operations", operations),
    ("decline", decline),
]:
    builder.add_node(name, fn)

builder.add_edge(START, "supervisor")
builder.add_conditional_edges(
    "supervisor",
    route,
    {
        "sales": "sales",
        "marketing": "marketing",
        "operations": "owner_approval",  # operations ALWAYS goes through the owner
        "FINISH": END,
    },
)
builder.add_conditional_edges(
    "owner_approval",
    after_approval,
    {"operations": "operations", "decline": "decline"},
)
for name in ["sales", "marketing", "operations", "decline"]:
    builder.add_edge(name, "supervisor")  # everyone reports back

graph = builder.compile(checkpointer=InMemorySaver())
