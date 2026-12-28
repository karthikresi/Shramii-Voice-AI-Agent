# LangGraph Workflow

```mermaid
flowchart TD
    START --> Calling[Calling Agent]
    Calling --> Route{Call outcome}
    Route -->|Confirmed / reschedule| Detail[Detail Collection Agent]
    Route -->|Cancel / no answer / DNC / invalid| Skip[Skip detail collection]
    Detail --> Decision[Deterministic Decision Agent]
    Skip --> Decision
    Decision --> Human{Human review needed?}
    Human -->|Yes| Interrupt[Persist checkpoint, then interrupt]
    Interrupt --> Resume[Pending approval endpoint / Command resume]
    Human -->|No| Persist[Persist decision log]
    Resume --> Persist
    Persist --> END
```

In explicit local demo mode without `DATABASE_URL`, the graph uses LangGraph's
in-memory saver. When `DATABASE_URL` is configured, the first workflow run
initializes and uses `PostgresSaver`; approval state is checkpointed before
interrupt and can be resumed with the stable `thread_id` after reopening the
workflow or restarting the API. `GET /workflow/pending` lets the voice console
restore the pending approval after reload.

The database-backed pause/reopen/resume test uses a unique thread ID and deletes
only that thread. PostgreSQL checkpointer support tables are created only if
missing; existing business tables and records are not reset.
