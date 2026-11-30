import os
import csv
import uuid
from langgraph.types import Command
from pydantic import ValidationError
from graph import graph, RepairBooking

TEST_CSV = "data/orders.csv"

def count_csv_rows(path: str = TEST_CSV) -> int:
    """Return number of data rows in the target CSV file (excluding header)."""
    if not os.path.exists(path):
        return 0
    with open(path, "r", encoding="utf-8") as f:
        reader = csv.reader(f)
        rows = list(reader)
        return max(0, len(rows) - 1) if rows else 0

def test_yes_approval_path():
    """Test full YES approval flow: StateGraph reaches operations and saves row."""
    # Ensure fresh start or record initial row count
    initial_rows = count_csv_rows()
    thread_id = f"test-yes-{uuid.uuid4()}"
    config = {"configurable": {"thread_id": thread_id}}

    msg = "I am Ravi, 2 battery replacements for tomorrow"
    result = graph.invoke({"message": msg}, config)

    # 1. Assert graph paused at human interrupt
    assert "__interrupt__" in result, "Graph must pause at owner_approval with __interrupt__"
    interrupt_payload = result["__interrupt__"][0].value
    booking = interrupt_payload.get("booking") or interrupt_payload.get("order")

    assert booking["name"] == "Ravi"
    assert booking["service"] == "battery replacement"
    assert booking["qty"] == 2
    assert booking["total"] == 2400

    # 2. Resume with "yes"
    resumed_result = graph.invoke(Command(resume="yes"), config)

    # 3. Assert reply and CSV row count increased by exactly 1
    assert "Confirmed, Ravi!" in resumed_result["reply"]
    assert "Total: Rs 2400" in resumed_result["reply"]

    final_rows = count_csv_rows()
    assert final_rows == initial_rows + 1, f"Expected 1 new row, got {final_rows - initial_rows}"
    print(" [PASS] test_yes_approval_path succeeded!")

def test_no_decline_path():
    """Test full NO rejection flow: StateGraph reaches decline and does NOT save row."""
    initial_rows = count_csv_rows()
    thread_id = f"test-no-{uuid.uuid4()}"
    config = {"configurable": {"thread_id": thread_id}}

    msg = "I am Priya, 1 screen replacement for Friday"
    result = graph.invoke({"message": msg}, config)

    # 1. Assert graph paused at human interrupt
    assert "__interrupt__" in result, "Graph must pause at owner_approval"
    interrupt_payload = result["__interrupt__"][0].value
    booking = interrupt_payload.get("booking") or interrupt_payload.get("order")
    assert booking["name"] == "Priya"
    assert booking["service"] == "screen replacement"

    # 2. Resume with "no"
    resumed_result = graph.invoke(Command(resume="no"), config)

    # 3. Assert decline reply and no new rows added
    assert "cannot confirm this booking" in resumed_result["reply"]
    final_rows = count_csv_rows()
    assert final_rows == initial_rows, f"No rows should be added on decline, but rows changed from {initial_rows} to {final_rows}"
    print(" [PASS] test_no_decline_path succeeded!")

def test_pydantic_invalid_service_rejected():
    """Test that invalid services fail Pydantic validation before owner is asked."""
    try:
        # Invalid service not in Literal definition
        RepairBooking(
            name="Alice",
            service="donut repair",
            qty=1,
            date="tomorrow"
        )
        assert False, "Pydantic should have raised ValidationError for invalid service"
    except ValidationError:
        print(" [PASS] test_pydantic_invalid_service_rejected succeeded!")

if __name__ == "__main__":
    print("\n--- Running Day 7 Approval Graph Automated Tests ---")
    test_pydantic_invalid_service_rejected()
    test_yes_approval_path()
    test_no_decline_path()
    print("\nAll automated tests passed successfully!\n")
