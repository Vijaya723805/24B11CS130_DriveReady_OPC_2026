import os
from typing import Literal
from typing_extensions import TypedDict
from pydantic import BaseModel, Field
from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import interrupt
from tools import llm, SERVICES, save_order, FallbackStructuredExtractor

# -------------------------------------------------------------
# 1. Pydantic Hand-off Schema
# -------------------------------------------------------------
class RepairBooking(BaseModel):
    """A device repair booking taken from a customer's message."""
    name: str = Field(description="Customer's first name")
    service: Literal["screen replacement", "battery replacement", "diagnostic check"] = Field(
        description="Repair service from our catalog"
    )
    qty: int = Field(description="Number of devices to service", ge=1)
    date: str = Field(description="Drop-off or appointment date as stated by customer")
    express: bool = Field(default=False, description="True if customer requested same-day express service")

# Aliases for backward compatibility
Order = RepairBooking
Booking = RepairBooking

# -------------------------------------------------------------
# 2. Graph State
# -------------------------------------------------------------
class RepairState(TypedDict, total=False):
    message: str      # Customer's raw chat message
    booking: dict      # Clean structured draft prepared by Sales & Support
    order: dict        # Alias to booking for compatibility
    approved: bool     # Decision recorded by the Owner Approval node
    reply: str         # Final message back to customer

BakeryState = RepairState  # Alias

# -------------------------------------------------------------
# 3. Structured Extractor Configuration
# -------------------------------------------------------------
if llm is not None:
    extractor = llm.with_structured_output(RepairBooking)
else:
    extractor = FallbackStructuredExtractor(RepairBooking)

# -------------------------------------------------------------
# 4. Graph Nodes
# -------------------------------------------------------------
def sales(state: RepairState) -> dict:
    """Sales & Support Node: Talks to the customer and prepares a draft booking."""
    booking_obj = extractor.invoke(state["message"])
    booking_dict = booking_obj.model_dump()
    
    # Calculate total pricing based on verified service catalog
    unit_price = SERVICES.get(booking_dict["service"], 0)
    total = unit_price * booking_dict["qty"]
    booking_dict["total"] = total
    
    return {
        "booking": booking_dict,
        "order": booking_dict,
    }

def owner_approval(state: RepairState) -> dict:
    """Owner Approval Node: Pauses execution and requests authorization from the owner."""
    booking_info = state.get("booking") or state.get("order", {})
    decision = interrupt({
        "question": "Approve this repair booking?",
        "booking": booking_info,
        "order": booking_info,
    })
    is_approved = str(decision).strip().lower() in ("yes", "y", "approve", "approved", "true")
    return {"approved": is_approved}

def operations(state: RepairState) -> dict:
    """Operations Node: Records confirmed bookings and confirms fulfillment."""
    b = state.get("booking") or state.get("order", {})
    save_order(b)
    service_name = b.get("service") or b.get("item", "service")
    return {
        "reply": f"Confirmed, {b['name']}! {b['qty']} x {service_name} scheduled for {b['date']}. Total: Rs {b['total']}."
    }

def decline(state: RepairState) -> dict:
    """Decline Node: Rejection response when owner does not approve."""
    b = state.get("booking") or state.get("order", {})
    customer_name = b.get("name", "Customer")
    return {
        "reply": f"Sorry {customer_name}, we cannot confirm this booking right now. The lab manager will contact you shortly."
    }

# -------------------------------------------------------------
# 5. Conditional Routing Logic
# -------------------------------------------------------------
def after_approval(state: RepairState) -> str:
    """Route to operations on approval; route to decline on rejection."""
    return "operations" if state.get("approved", False) else "decline"

# -------------------------------------------------------------
# 6. Graph Assembly & Compilation
# -------------------------------------------------------------
builder = StateGraph(RepairState)

builder.add_node("sales", sales)
builder.add_node("owner_approval", owner_approval)
builder.add_node("operations", operations)
builder.add_node("decline", decline)

builder.add_edge(START, "sales")
builder.add_edge("sales", "owner_approval")
builder.add_conditional_edges(
    "owner_approval",
    after_approval,
    {"operations": "operations", "decline": "decline"}
)
builder.add_edge("operations", END)
builder.add_edge("decline", END)

# Compile with InMemorySaver to persist state across interrupts
graph = builder.compile(checkpointer=InMemorySaver())
