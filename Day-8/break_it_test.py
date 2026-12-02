"""
Break-It-On-Purpose Experiment (Day 8 Lab)

Objective:
1. Remove the code rules from `supervisor` (no `if "approved" in state`, etc.).
2. Set `recursion_limit` to 6.
3. Run an order and observe what happens + what `team.log` shows.
"""

import json
import logging
import os
import uuid
from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command
from langgraph.errors import GraphRecursionError

BREAK_LOG = "break_team.log"
if os.path.exists(BREAK_LOG):
    os.remove(BREAK_LOG)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(message)s",
    handlers=[logging.FileHandler(BREAK_LOG, encoding="utf-8"), logging.StreamHandler()],
    force=True,
)
log = logging.getLogger("team")

from tools import llm  # noqa: E402
from agents import sales, marketing, owner_approval, operations, decline  # noqa: E402
from team import TeamState, Decision, SUPERVISOR_PROMPT, route, after_approval  # noqa: E402

decider = llm.with_structured_output(Decision) if llm is not None else None


def _ruleless_offline_decide(summary: dict) -> Decision:
    """
    Simulates a supervisor WITHOUT the protective code rules.
    Notice `summary` only exposes `message`, `done`, and `has_order` — NOT `approved`.
    Without the `if "approved" in state:` code rule, once `operations` finishes, the
    model sees the customer order message and `has_order: True` without knowing the
    order is already approved/handled, and keeps dispatching workers in a loop.
    """
    done = summary["done"]
    if not done:
        return Decision(next="sales", reason="customer wants to book")
    if done == ["sales"] and summary["has_order"]:
        return Decision(next="operations", reason="complete order ready for operations")
    return Decision(next="sales", reason="follow up on customer order (no FINISH rule!)")


def supervisor_no_rules(state: TeamState) -> dict:
    """INTENTIONALLY FLAWED SUPERVISOR: code rules removed!"""
    done = state.get("done", [])
    summary = {
        "message": state["message"],
        "done": done,
        "has_order": "order" in state,
    }
    if decider is not None:
        d = decider.invoke([("system", SUPERVISOR_PROMPT), ("human", json.dumps(summary))])
    else:
        d = _ruleless_offline_decide(summary)

    log.info("supervisor (NO RULES) -> %s (%s)", d.next, d.reason)
    return {"next": d.next}


def run_break_experiment():
    print("=" * 70)
    print(" EXPERIMENT: Break It On Purpose (No Code Rules + recursion_limit=6)")
    print("=" * 70)

    builder = StateGraph(TeamState)
    for name, fn in [
        ("supervisor", supervisor_no_rules),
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
            "operations": "owner_approval",
            "FINISH": END,
        },
    )
    builder.add_conditional_edges(
        "owner_approval",
        after_approval,
        {"operations": "operations", "decline": "decline"},
    )
    for name in ["sales", "marketing", "operations", "decline"]:
        builder.add_edge(name, "supervisor")

    broken_graph = builder.compile(checkpointer=InMemorySaver())

    config = {"configurable": {"thread_id": f"break-{uuid.uuid4()}"}, "recursion_limit": 6}
    msg = "I'm Ravi, 2 express battery replacements for 24 Dec"

    try:
        print("\n--- Invoking order with recursion_limit=6 (exact app.py flow) ---")
        result = broken_graph.invoke({"message": msg, "done": []}, config)

        if "__interrupt__" in result:
            o = result["__interrupt__"][0].value["order"]
            print(f"OWNER PROMPT: Approve {o['name']} · {o['qty']} x {o['service']} · Rs {o['total']} -> yes")
            result = broken_graph.invoke(Command(resume="yes"), config)

        print("Completed normally:", result.get("reply"))
    except GraphRecursionError as e:
        log.error("GraphRecursionError: %s", e)
        print("\n[CAUGHT] GraphRecursionError triggered at recursion_limit=6!")
        print(f"Error detail: {e}")
        print("App fallback reply: Sorry, that took longer than expected. The owner will reply personally.")

    print("\n--- Contents of break_team.log ---")
    with open(BREAK_LOG, "r", encoding="utf-8") as f:
        print(f.read())


if __name__ == "__main__":
    run_break_experiment()
