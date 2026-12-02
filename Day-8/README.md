# Agentic AI — Day 8: An AI Workforce with a Supervisor

Welcome to **Day 8** of the Agentic AI curriculum. Building on our Day 7 standalone VS Code project, today we expand **NovaTech Device Repair Lab** into a full multi-agent workforce with three specialized workers (**Marketing**, **Sales & Support**, and **Operations**) coordinated by a central **Supervisor**, protected by code rules, a `recursion_limit` fuse, and persistent logging (`team.log`).

---

## 📋 Table of Contents
1. [Role Cards for NovaTech Device Repair Lab](#1-role-cards-for-novatech-device-repair-lab)
2. [Shared-State Contract (`TeamState`)](#2-shared-state-contract-teamstate)
3. [Project Structure & Supervisor Graph](#3-project-structure--supervisor-graph)
4. [Break-It-On-Purpose Experiment (`recursion_limit=6`)](#4-break-it-on-purpose-experiment-recursion_limit6)
5. [Multi-Agent Sign-Off Tests & `team.log`](#5-multi-agent-sign-off-tests--teamlog)
6. [Running the Application](#6-running-the-application)

---

## 1. Role Cards for NovaTech Device Repair Lab

Before writing code, every worker in the NovaTech team gets an explicit one-page role card:

| Field | **Marketing** | **Sales & Support** | **Operations** |
| :--- | :--- | :--- | :--- |
| **Job** | Draft short Instagram promotions and seasonal offers for the owner | Answer customer FAQs, quote prices, check store hours, and collect complete repair bookings | Persist owner-approved bookings to CSV and generate customer invoices |
| **Tools** | None (writing only) | `get_price`, `is_open`, `search_faq` (ChromaDB) | `save_order` |
| **Reads** | `message` | `message` | `order` |
| **Writes** | `post`, `reply`, `done` | `reply`, `order`, `done` | `invoice`, `reply`, `done` |
| **Needs Approval?** | Yes, owner reviews draft before posting | Only if custom discounts are requested | **Always** — supervisor routes `"operations"` through `owner_approval` (`interrupt()`) |
| **Never** | Invent prices, discounts, or post directly without owner review | Promise unverified turnaround times or write directly to `data/orders.csv` | Modify the `order` fields or engage in open-ended sales chat |

---

## 2. Shared-State Contract (`TeamState`)

Agents never call each other directly; they pass work through a single shared state dictionary defined in `team.py`. Each key has strict read/write ownership ("one writer per important key"):

```python
class TeamState(TypedDict, total=False):
    message: str      # written by: app.py          | read by: supervisor, sales, marketing
    reply: str        # written by: agents          | read by: app.py (sent to customer/owner)
    order: dict       # written by: sales ONLY      | read by: owner_approval, operations
    approved: bool    # written by: owner_approval  | read by: supervisor, after_approval
    invoice: str      # written by: operations ONLY | read by: app.py
    post: str         # written by: marketing ONLY  | read by: owner (via reply)
    done: list        # written by: each agent      | read by: supervisor
    next: str         # written by: supervisor ONLY | read by: route edge
```

---

## 3. Project Structure & Supervisor Graph

Dependencies flow strictly one way (`tools.py` → `agents.py` → `team.py` → `app.py`):

```
Day-8/
├── .env                # Secret GROQ_API_KEY (IGNORED by Git)
├── .env.example        # Sanitized environment template
├── .gitignore          # Excludes .env, .venv/, __pycache__/, team.log, data/chroma/, data/*.csv
├── requirements.txt    # langchain, langchain-groq, langgraph, chromadb, pydantic, python-dotenv
├── tools.py            # SERVICES, HOURS, 12 NovaTech FAQs (ChromaDB), save_order, @tools
├── agents.py           # RepairBooking/OrderCheck schemas, sales, marketing, owner_approval, operations, decline
├── team.py             # TeamState contract, supervisor (code rules + LLM judgement), StateGraph
├── app.py              # Interactive CLI, logging to team.log, recursion_limit=15, Command(resume=...)
├── test_team.py        # 5 automated multi-agent sign-off tests
├── break_it_test.py    # Controlled experiment: ruleless supervisor + recursion_limit=6
└── README.md           # Day 8 documentation
```

### Architecture Diagram
```mermaid
flowchart TD
    START([START]) --> SUP["supervisor<br>(code rules first, then Decision)"]
    SUP -- "marketing" --> MKT["marketing<br>(draft post)"]
    SUP -- "sales" --> SAL["sales<br>(FAQ / booking draft)"]
    SUP -- "operations" --> OWN["owner_approval<br>(interrupt)"]
    SUP -- "FINISH" --> END_NODE([END])

    OWN -- "approved == True" --> OPS["operations<br>(save_order + invoice)"]
    OWN -- "approved == False" --> DEC["decline<br>(polite reply)"]

    MKT --> SUP
    SAL --> SUP
    OPS --> SUP
    DEC --> SUP
```

### How `supervisor` Decides
1. **Deterministic Code Rules (Free, Instant, Guaranteed):**
   - `if "approved" in state` → `FINISH` (`"order handled"`)
   - `elif "marketing" in done` → `FINISH` (`"post drafted"`)
   - `elif "sales" in done and not state.get("order")` → `FINISH` (`"customer answered"`)
2. **Model Judgement (`Decision` Literal):**
   - Only invoked when judgement is needed (e.g., classifying inbound messages or routing a newly created order to `operations`), returning `next` + a short `reason` logged to `team.log`.

---

## 4. Break-It-On-Purpose Experiment (`recursion_limit=6`)

In `break_it_test.py`, we intentionally removed the three protective code rules from `supervisor` and set `recursion_limit=6` in the run config, then processed the order `"I'm Ravi, 2 express battery replacements for 24 Dec"`.

### Run the Experiment
```powershell
.\.venv\Scripts\python.exe break_it_test.py
```

### What Happened
1. On the initial invocation, `supervisor` routed to `sales` (which extracted Ravi's booking) and then routed `operations` through `owner_approval`, pausing at `interrupt()`.
2. After resuming with `Command(resume="yes")`, `owner_approval` recorded `approved=True` and `operations` saved the booking and generated the invoice (`Rs 2400`).
3. Control returned to `supervisor (NO RULES)`. Because `summary` passed to the decider only contained `message`, `done`, and `has_order` (and **not** `approved`), and there was no `if "approved" in state:` rule to force `FINISH`, the supervisor kept re-dispatching `sales` repeatedly in a loop (`supervisor -> sales -> supervisor -> sales -> ...`).
4. At step 6, LangGraph tripped the safety fuse and raised **`GraphRecursionError`**:
   ```
   GraphRecursionError: Recursion limit of 6 reached without hitting a stop condition.
   ```
   `app.py`'s `except GraphRecursionError:` caught the exception and returned the graceful fallback reply: `"Sorry, that took longer than expected. The owner will reply personally."`

### What `break_team.log` Showed
```text
2026-12-02 10:28:50,649 supervisor (NO RULES) -> sales (customer wants to book)
2026-12-02 10:28:50,651 sales: order={'name': 'Ravi', 'service': 'battery replacement', 'qty': 2, 'date': '24 dec', 'express': True, 'total': 2400}
2026-12-02 10:28:50,652 supervisor (NO RULES) -> operations (complete order ready for operations)
2026-12-02 10:28:50,654 owner_approval: approved=True
2026-12-02 10:28:50,656 operations: saved and invoiced Rs 2400
2026-12-02 10:28:50,657 supervisor (NO RULES) -> sales (follow up on customer order (no FINISH rule!))
2026-12-02 10:28:50,659 sales: order={'name': 'Ravi', 'service': 'battery replacement', 'qty': 2, 'date': '24 dec', 'express': True, 'total': 2400}
2026-12-02 10:28:50,660 supervisor (NO RULES) -> sales (follow up on customer order (no FINISH rule!))
2026-12-02 10:28:50,661 sales: order={'name': 'Ravi', 'service': 'battery replacement', 'qty': 2, 'date': '24 dec', 'express': True, 'total': 2400}
2026-12-02 10:28:50,663 supervisor (NO RULES) -> sales (follow up on customer order (no FINISH rule!))
2026-12-02 10:28:50,664 sales: order={'name': 'Ravi', 'service': 'battery replacement', 'qty': 2, 'date': '24 dec', 'express': True, 'total': 2400}
2026-12-02 10:28:50,665 GraphRecursionError: Recursion limit of 6 reached without hitting a stop condition.
```
**Key Takeaway:** `recursion_limit` acts as an essential circuit breaker ("fuse") against wasted tokens and infinite waits, while deterministic code rules in `supervisor` prevent the loop from starting in the first place.

---

## 5. Multi-Agent Sign-Off Tests & `team.log`

All 5 owner sign-off scenarios are automated in `test_team.py`:
```powershell
.\.venv\Scripts\python.exe test_team.py
```

### Verified Results
1. **Customer FAQ (`"Do you offer doorstep pickup?"`)** → `sales` retrieves via ChromaDB `search_faq` → `FINISH` without asking owner approval.
2. **Booking Approved (`"I'm Ravi, 2 express battery replacements for 24 Dec"`, owner answers `"yes"`)** → `sales` → `owner_approval` → `operations` → invoice generated and **1 row added** to `data/orders.csv`.
3. **Booking Declined (`"I'm Priya, 1 screen replacement for 25 Dec"`, owner answers `"no"`)** → `sales` → `owner_approval` → `decline` → polite reply, **`data/orders.csv` unchanged**.
4. **Owner Marketing Request (`"Owner: write a weekend offer post for our screen replacements"`)** → `marketing` → draft post returned for owner review.
5. **Log Verification (`team.log`)** → confirms timestamps, supervisor routing decisions, reasons, and agent outcomes are persisted (and `team.log` + `.env` are excluded from Git via `.gitignore`).

---

## 6. Running the Application

1. Activate the virtual environment:
   ```powershell
   .venv\Scripts\activate
   ```
2. Copy `.env.example` to `.env` and add your Groq API key (`GROQ_API_KEY=...`). *(An offline fallback is built in if no key is configured.)*
3. Start the interactive CLI:
   ```powershell
   python app.py
   ```
