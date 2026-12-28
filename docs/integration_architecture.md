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
