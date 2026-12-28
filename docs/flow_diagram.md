# Shramii Voice AI Agent — Workflow Diagram

## End-to-End Agent Workflow

```mermaid
flowchart TD
    A[Customer] --> B[Browser Voice or Text Interface]
    B --> C[FastAPI Backend]
    C --> D[LangGraph Shared Workflow State]

    D --> E[Calling Agent]
    E --> F{Call response / customer intent}

    F -->|Continue / details needed| G[Detail Collection Agent]
    F -->|No answer / opt out / cancellation| H[Conditional Skip or Exit Path]

    G --> I[Extract appliance, problem, landmark and preferred time]
    I --> J[Validate missing or ambiguous details]
    J --> K[Decision Agent]

    H --> K

    K <--> L[FAQ and Policy Retrieval]
    L <--> M[Chroma Vector Store]

    K --> N{Decision}
    N -->|Available slot| O[Appointment decision]
    N -->|Slot unavailable| P[Alternative / Waiting List]
    N -->|Unsafe or ambiguous| Q[Human Approval Interrupt]

    Q -->|Approve / reject| R[Resume from saved checkpoint]
    R --> K

    O --> S[Persist workflow result]
    P --> S
    K --> T[Agent logs and extracted details]
    S --> U[Final response to customer]
    T --> V[MongoDB persistence adapter]
    S --> W[PostgreSQL business-data adapter]
    D --> X[PostgreSQL LangGraph Checkpointer]
```

## Agent Responsibilities

### 1. Calling Agent
- Handles the initial customer interaction.
- Processes call-response choices and customer intent.
- Identifies cases such as no answer, cancellation, and do-not-call requests.
- Passes relevant information to the next workflow step.

### 2. Detail Collection Agent
- Extracts appliance, problem, landmark, preferred time, language, and urgency.
- Identifies missing or ambiguous information.
- Uses structured extraction with a deterministic fallback when the external model is unavailable.

### 3. Decision Agent
- Evaluates the collected repair details.
- Checks technician and slot availability through the configured data adapter.
- Determines scheduling, alternative-slot, waiting-list, or human-review outcomes.
- Uses FAQ retrieval when a customer asks a supported knowledge question.

## Human-in-the-Loop

When a request is unsafe or ambiguous, the workflow can pause for human review. LangGraph saves the workflow checkpoint. After approval or rejection, the workflow resumes from the saved state.

## Data and Integration Notes

- FastAPI exposes backend endpoints.
- Streamlit provides the dashboard.
- LangGraph coordinates the agents and workflow state.
- Chroma supports local FAQ retrieval.
- PostgreSQL supports workflow checkpointing and live business-data integration.
- MongoDB supports flexible transcript and agent-log persistence when live mode is enabled.

**Demo limitation:** The supplied demo configuration uses mock business records and in-memory MongoDB data. PostgreSQL is used for workflow checkpoints when configured. Live database integration tests are separate from the mock-backed demo.

**Not implemented:** Real telephone calls, outbound SMS, and a live telephony-provider integration.
