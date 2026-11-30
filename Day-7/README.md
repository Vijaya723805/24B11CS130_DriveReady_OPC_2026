# Agentic AI — Day 7: VS Code, Hand-offs, and Owner Approval (Human-in-the-Loop)

Welcome to **Day 7** of the Agentic AI curriculum. Today's project transitions our agent architecture out of single-file Google Colab notebooks into a production-style, standalone local software project built with **VS Code**, **LangGraph**, **Pydantic**, and virtual environments.

The project models the core operational pipeline for **NovaTech Device Repair Lab**: dividing work between customer-facing intake and operational fulfillment, separated by an explicit **Owner Approval** gate (`interrupt()`).

---

## 📋 Table of Contents
1. [From Colab to VS Code: Project Setup](#1-from-colab-to-vs-code-project-setup)
2. [Role Split: Intake vs Operations](#2-role-split-intake-vs-operations)
3. [The Hand-off: Pydantic State Schema](#3-the-hand-off-pydantic-state-schema)
4. [Four-Node Approval Graph Architecture](#4-four-node-approval-graph-architecture)
5. [Testing the Yes & No Approval Paths](#5-testing-the-yes--no-approval-paths)
6. [Break-It-On-Purpose: Interrupt Replay Experiment](#6-break-it-on-purpose-interrupt-replay-experiment)
7. [Running the Application](#7-running-the-application)

---

## 1. From Colab to VS Code: Project Setup

In Week 1 (Days 1–6), code lived in isolated Colab notebooks. For production systems (and persistent bot listeners like Telegram or WhatsApp), we structure the codebase into modular Python files, dedicated virtual environments (`.venv`), and local secret managers (`.env`).

### Project Layout
```
Day-7/
├── .env                # Secret API keys (IGNORED by Git, never committed)
├── .env.example        # Sanitized template for environment configuration
├── .gitignore          # Excludes .env, .venv/, __pycache__/, and data/*.csv
├── requirements.txt    # Frozen dependencies (langchain, langgraph, pydantic, etc.)
├── tools.py            # Service catalog, pricing, CSV persistence, fallback extractor
├── graph.py            # LangGraph StateGraph, nodes, edges, InMemorySaver checkpointer
├── app.py              # Interactive CLI with interrupt handling and resume command
├── test_graph.py       # Automated test suite for YES, NO, and validation flows
├── break_it_test.py    # Controlled experiment demonstrating replay side-effects
└── README.md           # Day 7 documentation and analysis
```

### Git & Secrets Safety
The `.gitignore` file was created and verified **before** any Git commits:
```gitignore
# Environment secrets
.env
.env.*
!.env.example

# Virtual environment
.venv/
venv/
env/

# Python cache & build
__pycache__/
*.py[cod]

# Runtime records
data/*.csv
!data/.gitkeep
```
> [!IMPORTANT]
> Git status explicitly confirms that `.env` and `.venv/` are completely untracked and excluded from version control, preventing API token leaks to public GitHub repositories.

---

## 2. Role Split: Intake vs Operations

Rather than having a single overloaded agent attempt to converse, answer questions, price jobs, authorize requests, and write to internal records, the workflow is partitioned into two specialized roles separated by a human gate:

1. **Role 1 (Intake & Support / Sales):**
   > *"The Intake & Support Specialist interacts directly with the customer, gathers device defect details, and prepares a validated, structured draft repair booking with calculated catalog pricing."*

2. **Role 2 (Workshop Operations & Fulfillment):**
   > *"The Workshop Operations Manager reviews repair queue capacity, receives owner-authorized bookings, and records confirmed service jobs into the permanent workshop records for technician dispatch."*

### Why Split?
- **Different Tool Permissions:** Talking to users requires natural language empathy; modifying business records requires strict data consistency and authority.
- **Clashing Prompts:** Customer chat must be conversational and accommodating; internal recording must be rigorous and rule-bound.
- **Human-in-the-Loop Checkpoint:** Unapproved promises or premature database insertions cost real money and cause operational friction.

---

## 3. The Hand-off: Pydantic State Schema

Agents do not communicate through direct socket or email calls; they communicate through a shared, strongly-typed state schema. The **baton** passed from Intake to Operations is the verified `RepairBooking` model.

### Pydantic Model (`graph.py`)
```python
from typing import Literal
from pydantic import BaseModel, Field

class RepairBooking(BaseModel):
    """A device repair booking taken from a customer's message."""
    name: str = Field(description="Customer's first name")
    service: Literal["screen replacement", "battery replacement", "diagnostic check"] = Field(
        description="Repair service from our catalog"
    )
    qty: int = Field(description="Number of devices to service", ge=1)
    date: str = Field(description="Drop-off or appointment date as stated by customer")
    express: bool = Field(default=False, description="True if customer requested same-day express service")
```

### State TypedDict (`graph.py`)
```python
from typing_extensions import TypedDict

class RepairState(TypedDict, total=False):
    message: str       # Inbound customer message
    booking: dict      # Clean validated draft prepared by Intake
    order: dict        # Alias to booking for backward compatibility
    approved: bool     # Human owner's authorization decision
    reply: str         # Final message back to the customer
```

---

## 4. Four-Node Approval Graph Architecture

The workflow is compiled as a `StateGraph` backed by an `InMemorySaver` checkpointer. State is snapshotted after every node transition, enabling pauses and resumes using a `thread_id`.

```mermaid
flowchart LR
    START([START]) --> sales["sales<br>(Intake & Pricing)"]
    sales --> owner["owner_approval<br>(interrupt)"]
    owner -- "state['approved'] == True" --> ops["operations<br>(save_order)"]
    owner -- "state['approved'] == False" --> dec["decline<br>(polite reply)"]
    ops --> END_NODE([END])
    dec --> END_NODE
```

### Node Mechanics
1. **`sales` (Intake):** Uses structured LLM output (or fallback schema extractor) to parse raw customer input into `RepairBooking`, looks up `SERVICES[service]` (e.g. Screen = Rs 2,500, Battery = Rs 1,200), and records `total` in state.
2. **`owner_approval` (Interrupt):** Halts graph execution via `interrupt({"question": "Approve this repair booking?", "booking": state["booking"]})`. The graph saves thread state to memory and returns control to the host caller.
3. **`operations` (Fulfillment):** Executes ONLY if `after_approval` routes to `operations`. Calls `save_order(state["booking"])` to append the record to `data/orders.csv` and returns confirmation.
4. **`decline` (Rejection):** Executes when the owner declines. Returns a polite notification without altering database records.

---

## 5. Testing the Yes & No Approval Paths

Automated test script `test_graph.py` verifies all execution paths:

### 1. The YES Path (Approval & Persistence)
- Input: `"I am Ravi, 2 battery replacements for tomorrow"`
- Graph halts at `owner_approval`: asserts `__interrupt__` is present, validates `name="Ravi"`, `qty=2`, `total=2400`.
- Resume: `graph.invoke(Command(resume="yes"), config)`
- Verification: Bot outputs `"Confirmed, Ravi! 2 x battery replacement scheduled for tomorrow. Total: Rs 2400."` and CSV row count increments by exactly 1.

### 2. The NO Path (Decline & Zero Write)
- Input: `"I am Priya, 1 screen replacement for Friday"`
- Graph halts at `owner_approval`.
- Resume: `graph.invoke(Command(resume="no"), config)`
- Verification: Bot outputs `"Sorry Priya, we cannot confirm this booking right now..."` and CSV row count remains completely unchanged.

### 3. Pydantic Input Validation
- Input: Invalid service `"donut repair"`
- Pydantic immediately rejects the request via `ValidationError` before the graph ever reaches or interrupts the business owner.

Run tests:
```powershell
.venv\Scripts\python test_graph.py
```
Output:
```
--- Running Day 7 Approval Graph Automated Tests ---
 [PASS] test_pydantic_invalid_service_rejected succeeded!
 [PASS] test_yes_approval_path succeeded!
 [PASS] test_no_decline_path succeeded!

All automated tests passed successfully!
```

---

## 6. Break-It-On-Purpose: Interrupt Replay Experiment

### The Flawed Implementation
In `break_it_test.py`, the approval node is intentionally corrupted by placing `save_order` **before** the `interrupt()` call:

```python
def buggy_owner_approval(state: RepairState) -> dict:
    # ❌ BUG: Mutating side-effect placed ABOVE interrupt!
    save_order(state["booking"], path=BREAK_CSV)
    
    decision = interrupt({"question": "Approve this booking?", "booking": state["booking"]})
    return {"approved": str(decision).strip().lower() in ("yes", "y")}
```

### Experiment Run & Row Count
```powershell
.venv\Scripts\python break_it_test.py
```

Results observed:
1. **At initial pause (before owner answers):**
   - Row count in `data/break_test_orders.csv` = **1 row**
2. **After resuming with `Command(resume="yes")` (single approval):**
   - Row count in `data/break_test_orders.csv` = **2 rows**

### Technical Explanation
1. **Premature Execution:** When `graph.invoke()` executes up to the interrupt, `save_order()` runs immediately. The order is written to disk before the human has even seen the request. If the owner subsequently inputs `"no"`, an unapproved order is already permanently recorded in the database.
2. **Node Replay on Resume:** When `graph.invoke(Command(resume="yes"))` is called with the thread configuration, LangGraph restores the checkpoint and **re-executes the paused node from its first instruction** down to the `interrupt()` call (which now resolves to `"yes"`). Because `save_order()` was placed above `interrupt()`, it executes a **second time**, creating a duplicate row.
3. **The Architectural Fix:** Nodes containing `interrupt()` must remain strictly idempotent. Never perform irreversible side-effects (database writes, emails, payment captures) before or inside an interrupt node. All persistence must be isolated in downstream nodes (`operations`) guarded by conditional routing.

---

## 7. Running the Application

### 1. Activate Environment
Windows (PowerShell):
```powershell
.venv\Scripts\activate
```
macOS / Linux:
```bash
source .venv/bin/activate
```

### 2. Configure Credentials
Copy `.env.example` to `.env` and add your Groq API key:
```env
GROQ_API_KEY=gsk_your_groq_api_key_here
```

### 3. Launch CLI
```powershell
python app.py
```

Sample interaction:
```
Customer (or 'quit'): I am Ravi, 2 battery replacements for tomorrow

--------------------------------------------------
 [OWNER APPROVAL REQUEST]
 Customer: Ravi
 Service : 2 x battery replacement
 Date    : tomorrow
 Express : False
 Total   : Rs 2400
--------------------------------------------------
OWNER: Approve this booking? (yes / no): yes

Bot: Confirmed, Ravi! 2 x battery replacement scheduled for tomorrow. Total: Rs 2400.
```
