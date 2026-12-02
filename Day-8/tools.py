import csv
import os
import chromadb
from dotenv import load_dotenv
from langchain.tools import tool

load_dotenv()  # reads GROQ_API_KEY from .env

# ---------------------------------------------------------------------
# NovaTech Device Repair Lab — Catalog, Hours, FAQs & Persistence
# ---------------------------------------------------------------------
SERVICES = {
    "screen replacement": 2500,
    "battery replacement": 1200,
    "diagnostic check": 300,
}
# Alias for compatibility with template references
MENU = SERVICES

HOURS = {
    "monday": "9 am to 8 pm",
    "tuesday": "9 am to 8 pm",
    "wednesday": "9 am to 8 pm",
    "thursday": "9 am to 8 pm",
    "friday": "9 am to 8 pm",
    "saturday": "9 am to 8 pm",
    "sunday": "10 am to 5 pm",
}

FAQS = {
    "warranty":      "All hardware repairs include a 90-day parts and labor warranty against manufacturer defects.",
    "turnaround":    "Standard repairs take 24 to 48 hours. Express same-day service is available if dropped off before 11 am.",
    "diagnostics":   "Initial diagnostic check is Rs 300, which is fully waived if you proceed with the recommended repair.",
    "data_safety":   "We do not erase user data during hardware repairs, but we strongly advise backing up your device before drop-off.",
    "doorstep":      "Doorstep pickup and return are available within 10 km for Rs 150, and free for repairs exceeding Rs 2,500.",
    "parts_quality": "We exclusively use OEM-grade certified replacement parts thoroughly tested for reliability.",
    "payment":       "We accept UPI, all major credit/debit cards, and cash upon service completion.",
    "water_damage":  "Water-damaged devices require specialized ultrasonic cleaning and diagnostic assessment before an estimate is provided.",
    "cancellation":  "You can reschedule or cancel your appointment free of charge up to 2 hours before the scheduled time slot.",
    "screen_guard":  "A complimentary tempered glass screen protector is included with every screen replacement.",
    "discounts":     "Corporate and student discounts (10% off labor) require a valid ID badge upon drop-off.",
    "pickup_hours":  "Device pickup is available during store hours: Monday to Saturday 9 am to 8 pm, Sunday 10 am to 5 pm.",
}

# Persistent ChromaDB vector store on disk
client = chromadb.PersistentClient(path="data/chroma")
faq = client.get_or_create_collection(name="novatech_faq")
faq.upsert(ids=list(FAQS.keys()), documents=list(FAQS.values()))


def save_order(order: dict, path: str = "data/orders.csv") -> None:
    """Append one approved repair booking/order to the orders CSV file."""
    os.makedirs(os.path.dirname(path) if os.path.dirname(path) else ".", exist_ok=True)
    is_new = not os.path.exists(path) or os.path.getsize(path) == 0
    fieldnames = ["name", "service", "qty", "date", "express", "total"]
    record = {
        "name": order.get("name", ""),
        "service": order.get("service") or order.get("item", ""),
        "qty": order.get("qty", 1),
        "date": order.get("date", ""),
        "express": order.get("express", False),
        "total": order.get("total", 0),
    }
    with open(path, "a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        if is_new:
            writer.writeheader()
        writer.writerow(record)


@tool
def get_price(service: str, qty: int = 1) -> str:
    """Get the total price in rupees for a quantity of one repair service.

    Args:
        service: Repair service, e.g. "screen replacement", "battery replacement" or "diagnostic check"
        qty: Number of devices to service
    """
    price = SERVICES.get(service.lower().strip())
    if price is None:
        return f"'{service}' is not in our catalog. We offer: {', '.join(SERVICES)}."
    return f"{qty} x {service} = Rs {price * qty}"


@tool
def is_open(day: str) -> str:
    """Check NovaTech Device Repair Lab's opening hours for a day of the week, e.g. 'sunday'."""
    hours = HOURS.get(day.lower().strip())
    return f"Open {hours} on {day}." if hours else f"'{day}' is not a valid day of the week."


@tool
def search_faq(question: str) -> str:
    """Search NovaTech Device Repair Lab's policies and FAQs: warranty, turnaround,
    diagnostics, data safety, doorstep pickup, parts quality, payment, water damage,
    cancellation, screen guard, discounts, and pickup hours.
    Use for any question about rules or policies, not for prices or opening hours."""
    results = faq.query(query_texts=[question], n_results=3)
    return "\n".join(results["documents"][0])


# Initialize ChatGroq LLM when a valid key is configured in .env
groq_api_key = os.getenv("GROQ_API_KEY", "")
has_live_key = bool(groq_api_key and not groq_api_key.startswith("gsk_your_groq"))

if has_live_key:
    from langchain_groq import ChatGroq
    llm = ChatGroq(model="openai/gpt-oss-120b", temperature=0.2, max_retries=3)
else:
    llm = None
