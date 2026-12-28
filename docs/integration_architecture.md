# Integration Architecture

```mermaid
flowchart LR
    UI[Streamlit dashboard] --> API[FastAPI]
    Phone[Future telephony provider] -->|call events| API
    API --> Graph[LangGraph workflow]
    Graph --> Calling[Calling Agent]
    Graph --> Detail[Detail Agent]
    Graph --> Decision[Decision Agent]
    Graph --> RAG[FAQ retriever]
    Calling --> PG[(Neon PostgreSQL)]
    Detail --> MG[(MongoDB Atlas)]
    Decision --> PG
    Booking[Existing booking platform] <-->|webhooks / REST| API
    PG --> Human[Human review queue]
```

FastAPI exposes REST endpoints for customers, visits, calls, workflows, schedules and human review. A future telephony provider can send keypress and transcript webhooks to the call endpoint; no real calling is implemented.

PostgreSQL stores transactional scheduling records. MongoDB stores transcripts and flexible agent logs. The existing booking platform should own customer notifications while Shramii receives and sends appointment events through versioned webhooks.

Failures use safe fallbacks: database errors are logged, work remains in human review, and external calls are retried with bounded exponential backoff. Scheduling mutations use transactions and slot uniqueness to prevent double booking.


## Integration inventory

### REST API surface

The implemented FastAPI routes are grouped as follows (see the interactive
`/docs` page for the exact request and response schemas):

| Route | Purpose |
|---|---|
| `/health` | Report database, retrieval, model and tracing status. |
| `/customers` | Customer lookup and customer operations. |
| `/technicians` | Technician lookup and availability data. |
| `/visits` | Visit creation and scheduling records. |
| `/waiting-list` | Waiting-list retrieval and updates. |
| `/workflow/run` | Submit a customer request to the LangGraph workflow. |
| `/calls/simulate` | Simulate a keypad/call response. |
| `/workflow/pending` | Retrieve a workflow waiting for human review. |
| `/workflow/approve` | Approve or reject and resume a pending workflow. |
| `/schedule/tomorrow` | Retrieve the schedule view. |
| `/human-review` | List human-review records. |
| `/logs` | Inspect transcript, detail and decision logs. |
| `/rag/query` | Query the FAQ retrieval workflow. |
| `/voice` | Serve the browser voice/text interface. |

The browser UI calls the FastAPI service. The workflow invokes the Calling,
Detail Collection and Decision agents and the FAQ retriever. A future
telephony integration would deliver call-status, keypad and transcript events
to the relevant API; outbound telephony is not implemented in this project.

### PostgreSQL business tables

| Table | Responsibility |
|---|---|
| `customers` | Customer identity, contact number and do-not-call flag. |
| `technicians` | Technician identity, skills and availability. |
| `visits` | Appointment, technician assignment, time interval, appliance and status. |
| `waiting_list` | Customers waiting for a matching freed appointment slot. |
| `call_responses` | Call outcome, customer response, transcript and timestamp. |
| `technician_schedule` | Technician-to-visit schedule entries and slot uniqueness. |

LangGraph checkpoint support tables are created by the PostgreSQL checkpointer
when required; they are separate from the six business tables.

### MongoDB collections

| Collection | Stored information |
|---|---|
| `call_transcripts` | Agent/customer transcript, call status and human-review flag. |
| `extracted_customer_details` | Source text and structured repair details. |
| `agent_decision_logs` | Scheduling decision, reason and review requirement. |

### Failure and safety handling

- Unknown keypad input and no-answer outcomes are recorded rather than treated
  as confirmation.
- Ambiguous time requests pause for clarification/human review.
- Burning smell, smoke, sparks and similar hazards are escalated; the FAQ
  advises disconnecting power and contacting human support.
- Unknown repair prices are not invented; the customer is directed to human
  support.
- Scheduling checks technician availability and overlapping intervals before
  booking. Database booking operations use transaction/locking safeguards.
- Configured database failures are surfaced as unavailable/degraded errors
  rather than silently switching to mock data.
- Future external webhooks should use authentication, idempotency keys,
  bounded retries and dead-letter/manual review handling. These are design
  recommendations for the future telephony/booking integration, not claims
  that a telephony provider is already connected.
