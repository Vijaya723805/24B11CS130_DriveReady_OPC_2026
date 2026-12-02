import logging
import re
from typing import Literal, Optional
from pydantic import BaseModel, Field
from langchain.agents import create_agent
from langgraph.types import interrupt
from tools import llm, SERVICES, get_price, is_open, search_faq, save_order

log = logging.getLogger("team")


# ---------------------------------------------------------------------
# Pydantic Hand-off Models
# ---------------------------------------------------------------------
class RepairBooking(BaseModel):
    name: str = Field(description="Customer's first name")
    service: Literal["screen replacement", "battery replacement", "diagnostic check"] = Field(
        description="Repair service from the NovaTech catalog"
    )
    qty: int = Field(description="Number of devices", ge=1)
    date: str = Field(description="Drop-off date as the customer said it")
    express: bool = Field(default=False, description="True if the customer asked for same-day express service")


class OrderCheck(BaseModel):
    complete: bool = Field(
        description="True only if name, service, quantity and drop-off date are ALL given"
    )
    order: Optional[RepairBooking] = Field(
        default=None, description="Fill only when complete is true"
    )


SALES_PROMPT = """You are Sales & Support for NovaTech Device Repair Lab.
Use get_price, is_open and search_faq; never guess. If the customer wants to book a repair,
make sure you have name, service, quantity, drop-off date and express preference; ask for anything missing.
When a booking is complete, tell them the total and that the owner will confirm it. Under 60 words."""


# ---------------------------------------------------------------------
# Live LLM Agents vs. Offline Local Fallback
# ---------------------------------------------------------------------
if llm is not None:
    sales_agent = create_agent(
        model=llm,
        tools=[get_price, is_open, search_faq],
        system_prompt=SALES_PROMPT,
    )
    checker = llm.with_structured_output(OrderCheck)
else:
    sales_agent = None
    checker = None


def _offline_extract_order(message: str) -> OrderCheck:
    """Offline structured booking extractor mimicking checker.invoke()."""
    msg = message.lower()

    # Check if a valid service is mentioned
    service = None
    for s in SERVICES:
        if s in msg:
            service = s
            break
    if not service:
        if "screen" in msg:
            service = "screen replacement"
        elif "battery" in msg:
            service = "battery replacement"
        elif "diagnostic" in msg:
            service = "diagnostic check"

    # Extract name
    name_match = re.search(r"(?:i'm|i am|im|name is|this is)\s+([a-zA-Z]+)", msg, re.IGNORECASE)
    name = name_match.group(1).capitalize() if name_match else None

    # Extract quantity
    qty_match = re.search(r"(\d+)\s*(?:express\s+)?(?:screen|battery|diagnostic|device|devices|x)?", msg)
    qty = int(qty_match.group(1)) if qty_match else 1

    # Extract date
    date_match = re.search(
        r"(?:for|on|by)\s+(\d{1,2}\s+[a-zA-Z]+|[a-zA-Z]+\s+\d{1,2}|tomorrow|today|monday|tuesday|wednesday|thursday|friday|saturday|sunday)",
        msg,
        re.IGNORECASE,
    )
    date = date_match.group(1) if date_match else None

    # Booking intent check
    wants_book = bool(service and name and date)
    if wants_book:
        express = "express" in msg or "same-day" in msg or "urgent" in msg
        booking = RepairBooking(name=name, service=service, qty=qty, date=date, express=express)
        return OrderCheck(complete=True, order=booking)
    return OrderCheck(complete=False, order=None)


def _offline_sales_reply(message: str, check: OrderCheck) -> str:
    """Offline Sales & Support handler that invokes real @tool functions."""
    msg = message.lower()
    if check.complete and check.order:
        o = check.order
        price_info = get_price.invoke({"service": o.service, "qty": o.qty})
        return f"Thanks {o.name}! {price_info}. The owner will confirm your booking for {o.date} shortly."

    # Handle opening hours query
    for day in ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"):
        if day in msg or "open" in msg or "hours" in msg or "timing" in msg:
            target_day = day if day in msg else "sunday"
            return is_open.invoke({"day": target_day})

    # Handle price query
    for srv in SERVICES:
        if srv in msg or srv.split()[0] in msg:
            if "price" in msg or "cost" in msg or "how much" in msg:
                return get_price.invoke({"service": srv, "qty": 1})

    # Handle general FAQ query via real ChromaDB vector search
    faq_answer = search_faq.invoke({"question": message})
    first_fact = faq_answer.split("\n")[0] if faq_answer else "Please share your device issue or repair request."
    return first_fact


# ---------------------------------------------------------------------
# Graph Agent Nodes
# ---------------------------------------------------------------------
def sales(state: dict) -> dict:
    """Sales & Support node: answers FAQs/prices or collects a complete booking."""
    msg = state["message"]
    if sales_agent is not None and checker is not None:
        result = sales_agent.invoke({"messages": [{"role": "user", "content": msg}]})
        reply_text = result["messages"][-1].content
        check = checker.invoke(msg)
    else:
        check = _offline_extract_order(msg)
        reply_text = _offline_sales_reply(msg, check)

    update = {
        "reply": reply_text,
        "done": state.get("done", []) + ["sales"],
    }
    if check.complete and check.order:
        o = check.order.model_dump()
        o["total"] = SERVICES[o["service"]] * o["qty"]
        update["order"] = o
    log.info("sales: order=%s", update.get("order"))
    return update


def marketing(state: dict) -> dict:
    """Marketing node: drafts short promotional posts for the owner to review."""
    msg = state["message"]
    if llm is not None:
        post = llm.invoke([
            (
                "system",
                "You write short, warm Instagram posts for NovaTech Device Repair Lab. "
                "Under 40 words. Never invent prices or offers the owner didn't give.",
            ),
            ("human", msg),
        ]).content
    else:
        topic = msg.replace("Owner:", "").replace("owner:", "").strip()
        post = (
            f"Cracked screen or tired battery? NovaTech Device Repair Lab has you covered! "
            f"90-day warranty & OEM parts. {topic.capitalize()} — drop by today!"
        )
    log.info("marketing: draft post written")
    return {
        "post": post,
        "reply": "Draft post for you to review:\n" + post,
        "done": state.get("done", []) + ["marketing"],
    }


def owner_approval(state: dict) -> dict:
    """Owner approval gate: pauses the graph using interrupt() until owner decides."""
    decision = interrupt({"question": "Approve this booking?", "order": state["order"]})
    approved = str(decision).strip().lower() in ("yes", "y")
    log.info("owner_approval: approved=%s", approved)
    return {"approved": approved}


def operations(state: dict) -> dict:
    """Operations node: persists approved bookings and generates an invoice."""
    o = state["order"]
    save_order(o)
    service_name = o.get("service") or o.get("item", "repair service")
    express_tag = " (express)" if o.get("express") else ""
    invoice = (
        f"INVOICE · NovaTech Device Repair Lab\n"
        f"{o['name']} · {o['qty']} x {service_name}{express_tag} · drop-off {o['date']}\n"
        f"Total: Rs {o['total']}"
    )
    log.info("operations: saved and invoiced Rs %s", o["total"])
    return {
        "invoice": invoice,
        "reply": f"Confirmed, {o['name']}!\n{invoice}",
        "done": state.get("done", []) + ["operations"],
    }


def decline(state: dict) -> dict:
    """Decline node: polite rejection when the owner says no."""
    log.info("decline: owner said no")
    return {
        "reply": "Sorry, we can't confirm this booking right now. The owner will contact you shortly."
    }
