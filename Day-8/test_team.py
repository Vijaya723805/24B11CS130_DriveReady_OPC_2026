"""
Multi-Agent Sign-Off Tests (Day 8)

Verifies all 5 owner sign-off scenarios for NovaTech Device Repair Lab:
1. Customer FAQ question -> sales answers via ChromaDB search_faq -> FINISH (no approval)
2. Complete booking + owner YES -> sales -> owner_approval -> operations -> invoice + CSV row
3. Complete booking + owner NO  -> sales -> owner_approval -> decline -> CSV unchanged
4. Owner marketing request     -> marketing -> draft post -> FINISH
5. team.log trace verification -> every step and supervisor reason recorded
"""

import csv
import logging
import os
import uuid
from langgraph.types import Command

# Configure logging to team.log BEFORE importing team
LOG_FILE = "team.log"
if os.path.exists(LOG_FILE):
    os.remove(LOG_FILE)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(message)s",
    handlers=[logging.FileHandler(LOG_FILE, encoding="utf-8"), logging.StreamHandler()],
    force=True,
)

from team import graph  # noqa: E402

ORDERS_CSV = "data/orders.csv"


def count_csv_rows(path: str = ORDERS_CSV) -> int:
    if not os.path.exists(path):
        return 0
    with open(path, "r", encoding="utf-8") as f:
        rows = list(csv.reader(f))
        return max(0, len(rows) - 1) if rows else 0


def run_signoff_tests():
    print("\n=== Running Day 8 Multi-Agent Sign-Off Tests ===\n")

    # Test 1: Customer FAQ question -> sales -> FINISH (no approval)
    cfg1 = {"configurable": {"thread_id": f"faq-{uuid.uuid4()}"}, "recursion_limit": 15}
    res1 = graph.invoke({"message": "Do you offer doorstep pickup?", "done": []}, cfg1)
    assert "__interrupt__" not in res1, "FAQ query should NOT ask for owner approval!"
    assert "10 km" in res1["reply"] or "pickup" in res1["reply"].lower(), f"Unexpected FAQ reply: {res1['reply']}"
    print("[PASS] Test 1 (FAQ): Answered directly without approval ->", res1["reply"])

    # Test 2: Complete booking + Owner YES -> invoice + row in data/orders.csv
    rows_before_yes = count_csv_rows()
    cfg2 = {"configurable": {"thread_id": f"yes-{uuid.uuid4()}"}, "recursion_limit": 15}
    res2_pause = graph.invoke(
        {"message": "I'm Ravi, 2 express battery replacements for 24 Dec", "done": []},
        cfg2,
    )
    assert "__interrupt__" in res2_pause, "Complete booking MUST pause at owner_approval!"
    o = res2_pause["__interrupt__"][0].value["order"]
    assert o["name"] == "Ravi" and o["qty"] == 2 and o["total"] == 2400

    res2_done = graph.invoke(Command(resume="yes"), cfg2)
    assert "Confirmed, Ravi!" in res2_done["reply"]
    assert "INVOICE" in res2_done["reply"]
    assert count_csv_rows() == rows_before_yes + 1, "Approved booking must append 1 row to data/orders.csv!"
    print("[PASS] Test 2 (Booking YES): Approved, invoiced & saved to CSV ->\n" + res2_done["reply"])

    # Test 3: Complete booking + Owner NO -> decline -> CSV unchanged
    rows_before_no = count_csv_rows()
    cfg3 = {"configurable": {"thread_id": f"no-{uuid.uuid4()}"}, "recursion_limit": 15}
    res3_pause = graph.invoke(
        {"message": "I'm Priya, 1 screen replacement for 25 Dec", "done": []},
        cfg3,
    )
    assert "__interrupt__" in res3_pause, "Complete booking MUST pause at owner_approval!"
    res3_done = graph.invoke(Command(resume="no"), cfg3)
    assert "can't confirm" in res3_done["reply"].lower()
    assert count_csv_rows() == rows_before_no, "Declined booking must NOT alter data/orders.csv!"
    print("[PASS] Test 3 (Booking NO): Declined politely, CSV unchanged ->", res3_done["reply"])

    # Test 4: Owner marketing request -> marketing -> draft post
    cfg4 = {"configurable": {"thread_id": f"mkt-{uuid.uuid4()}"}, "recursion_limit": 15}
    res4 = graph.invoke(
        {"message": "Owner: write a weekend offer post for our screen replacements", "done": []},
        cfg4,
    )
    assert "__interrupt__" not in res4, "Marketing draft should not trigger order approval!"
    assert "Draft post" in res4["reply"]
    print("[PASS] Test 4 (Marketing): Drafted promotional post ->\n" + res4["reply"])

    # Test 5: Check team.log contains every step and supervisor reasons
    assert os.path.exists(LOG_FILE), "team.log was not created!"
    with open(LOG_FILE, "r", encoding="utf-8") as f:
        log_text = f.read()
    for expected in [
        "supervisor -> sales",
        "supervisor -> operations",
        "owner_approval: approved=True",
        "operations: saved and invoiced",
        "owner_approval: approved=False",
        "decline: owner said no",
        "supervisor -> marketing",
        "marketing: draft post written",
        "supervisor -> FINISH",
    ]:
        assert expected in log_text, f"Missing expected log entry: {expected}"
    print("[PASS] Test 5 (team.log): All supervisor decisions, reasons, and agent actions logged.")
    print("\nAll 5 multi-agent sign-off tests passed!\n")


if __name__ == "__main__":
    run_signoff_tests()
