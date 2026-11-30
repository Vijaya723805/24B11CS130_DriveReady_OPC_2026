import csv
import os
import re
from dotenv import load_dotenv

# Load secret environment variables from .env
load_dotenv()

# Service catalog and pricing in rupees
SERVICES = {
    "screen replacement": 2500,
    "battery replacement": 1200,
    "diagnostic check": 300,
}
# Backward-compatibility alias
MENU = SERVICES

def save_order(order: dict, path: str = "data/orders.csv") -> None:
    """Append one approved repair order/booking to the records file."""
    os.makedirs(os.path.dirname(path) if os.path.dirname(path) else ".", exist_ok=True)
    is_new = not os.path.exists(path) or os.path.getsize(path) == 0
    fieldnames = ["name", "service", "qty", "date", "express", "total"]

    # Normalize fields if key variations exist
    record = {
        "name": order.get("name", ""),
        "service": order.get("service") or order.get("item", ""),
        "qty": order.get("qty", 1),
        "date": order.get("date", ""),
        "express": order.get("express") or order.get("eggless", False),
        "total": order.get("total", 0),
    }

    with open(path, "a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        if is_new:
            writer.writeheader()
        writer.writerow(record)

save_booking = save_order


class FallbackStructuredExtractor:
    """Fallback extractor when Groq API key is a placeholder or offline."""

    def __init__(self, schema):
        self.schema = schema

    def invoke(self, message: str):
        msg = message.lower()
        # Extract quantity
        qty_match = re.search(r"(\d+)\s*(device|devices|phone|phones|x)?", msg)
        qty = int(qty_match.group(1)) if qty_match else 1

        # Detect service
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
            elif "diagnostic" in msg or "check" in msg:
                service = "diagnostic check"
            else:
                # Let Pydantic validation raise an error for unknown items
                service = "unknown"

        # Detect name
        name = "Customer"
        name_match = re.search(r"(?:i am|i'm|name is|this is)\s+([a-zA-Z]+)", msg, re.IGNORECASE)
        if name_match:
            name = name_match.group(1).capitalize()
        else:
            first_word = message.strip().split()[0].rstrip(",.!")
            if first_word.isalpha() and first_word.lower() not in ("hi", "hello", "hey", "book", "need", "i"):
                name = first_word.capitalize()

        # Detect date
        date_match = re.search(r"(?:for|on|by)\s+([0-9]{1,2}(?:st|nd|rd|th)?\s+[a-zA-Z]+|[a-zA-Z]+\s+[0-9]{1,2}|tomorrow|today|friday|monday|tuesday|wednesday|thursday|saturday|sunday)", msg, re.IGNORECASE)
        date = date_match.group(1) if date_match else "Tomorrow"

        # Detect express service
        express = "express" in msg or "same-day" in msg or "urgent" in msg

        return self.schema(
            name=name,
            service=service,
            qty=qty,
            date=date,
            express=express
        )


# Initialize ChatGroq LLM
groq_api_key = os.getenv("GROQ_API_KEY", "")
is_real_key = bool(groq_api_key and not groq_api_key.startswith("gsk_your_groq"))

if is_real_key:
    try:
        from langchain_groq import ChatGroq
        llm = ChatGroq(model="openai/gpt-oss-20b", temperature=0.2, max_retries=3)
    except Exception:
        llm = None
else:
    llm = None
