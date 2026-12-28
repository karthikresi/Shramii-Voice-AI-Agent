# Shramii Voice AI Agent

Browser-based voice and text demo for appliance-repair calls. It does not place
telephone calls. The existing Calling, Detail Collection, and Decision agents
run in one conditional LangGraph workflow.

## Run locally

From `D:\Shramii-Voice-AI-Agent`, open two PowerShell terminals:

```powershell
.\venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

```powershell
.\venv\Scripts\python.exe -m streamlit run frontend\dashboard.py --server.address 127.0.0.1 --server.port 8501
```

Open `http://127.0.0.1:8501` and `http://127.0.0.1:8000/docs`.

## Complete one voice request

1. In Streamlit, confirm health reports `PostgreSQL: mock` for the supplied
   sample data, then click **Open voice console**.
2. Select a sample customer. Click **Start microphone**, allow browser
   microphone permission, and say: “My washing machine is not draining. Please
   visit in the afternoon.” If speech recognition is unsupported or denied,
   type the same request in the text box.
3. Review the displayed transcription and click **Send to repair agents**.
   The console shows the Calling, Detail, and Scheduling steps, extraction
   source, decision, and persisted-checkpoint status.
4. Click **Speak last response** to hear the browser-generated response.
   Ambiguous or unsafe requests pause for approval; approve/reject buttons
   resume that workflow. Pending approval is restored when the console reloads.

Browser speech recognition varies by browser and may require microphone
permission. Text entry remains available as a fallback. Speech synthesis uses
the browser and has no separate project model/API charge. Browser speech
recognition may use the browser vendor's own recognition service; this app does
not send voice audio to OpenAI.

## Data modes and integrations

`SHRAMII_MOCK_MODE=true` is the explicit demo setting in the provided root
configuration. It uses the included JSON sample customers, technicians, visits,
and waiting list; health reports `mock`. This prevents the demo from changing
business records in Neon or MongoDB. When `DATABASE_URL` is configured, workflow
checkpoints still use the PostgreSQL checkpointer.

Set `SHRAMII_MOCK_MODE=false` to use live PostgreSQL CRUD and MongoDB Atlas.
Unconfigured or unavailable services then report unavailable/degraded and return
HTTP 503 where needed; they do not silently fall back to mock records. The
existing six-table schema is used without dropping or recreating it. PostgreSQL
operations include customer/technician lookup and creation, visit creation,
waiting-list insertion/retrieval, call responses, and conflict-safe technician
booking. Booking uses a transaction-scoped advisory lock plus overlap checks.

The first live workflow run initializes LangGraph's PostgreSQL checkpoint
tables (`checkpoints`, `checkpoint_blobs`, `checkpoint_writes`) if they are
missing. These are additional support tables; existing business tables and
records are not reset. Checkpoint state uses a stable customer/thread ID and
can resume after an application restart.

Health reports database mode, retrieval/embedding mode, optional OpenAI mode,
LangSmith authorization mode, and checkpoint status without exposing secrets.

## Optional AI and tracing

OpenAI model calls are disabled by default after the configured account returned
`OpenAIRateLimitError`. The deterministic English/Hindi extraction fallback
continues to work and the UI reports `deterministic_fallback`. Chroma uses local
deterministic token-hash embeddings when OpenAI is disabled; lexical retrieval
is the fallback if Chroma is unavailable. No paid request is made unless
`SHRAMII_OPENAI_ENABLED=true` and an API key is configured.

LangSmith tracing was enabled during final verification and workflow runs
appeared in the LangSmith project. The submission evidence should include
screenshots of one successful run and one failed run, with each run's status
and trace details visible. Keep the API key private; never commit `.env`.

Keep `.env` private. `.env.example` contains placeholders only.

## Verify

```powershell
.\venv\Scripts\python.exe -m pytest -q
.\venv\Scripts\python.exe -m pip check
.\venv\Scripts\python.exe -m compileall -q app tests
```

The default test suite isolates external services. To run the two opt-in Neon
integration tests, which insert unique rows inside a transaction and roll them
back, run:

```powershell
$env:SHRAMII_RUN_POSTGRES_INTEGRATION = "1"
.\venv\Scripts\python.exe -m pytest -q tests\test_postgres_integration.py
Remove-Item Env:\SHRAMII_RUN_POSTGRES_INTEGRATION
```

The PostgreSQL checkpointer test creates its support tables if absent, pauses a
workflow, closes and reopens the workflow/checkpointer, resumes approval, and
deletes only its unique test thread.

## Current status

- **LIVE verified:** Neon SQL operations against the existing schema, booking
  conflict rejection, rollback cleanup, and PostgreSQL checkpoint resume across
  reopened workflow instances.
- **LIVE verified previously:** Atlas insert/readback through the three agent
  paths; current demo mode intentionally uses in-memory Mongo data to avoid
  production writes.
- **MOCK/FALLBACK:** The root demo configuration uses JSON business records,
  in-memory Mongo records, deterministic extraction, and local Chroma embeddings.
- **VERIFIED:** LangSmith received workflow runs during final verification.
  Refer to the separately submitted screenshots for the exact successful and
  failed run evidence.
- **NOT VERIFIED:** Successful OpenAI extraction/embeddings (rate limit), and
  browser microphone behavior on every browser.
- **NOT IMPLEMENTED:** Real telephony, phone calls, or outbound SMS.

## Demo Video

[Watch the three-minute project demonstration](https://drive.google.com/file/d/1xTSm3e6o8CGkWBC2s49XJ3t3VbNmBoMp/view?usp=sharing)

## Submission Evidence

The LangSmith trace screenshots are provided separately with the assignment
submission. They show the successful and failed workflow runs; the screenshots
are evidence and are not embedded in this repository.

See [assignment status](docs/assignment_status.md),
[test results](docs/test_results.md), and
[the three-minute demo script](docs/demo_script.md).

## Submission Documents

- [Workflow Flow Diagram](docs/flow_diagram.md)
- [Integration Architecture](docs/integration_architecture.md)
- [Test Results](docs/test_results.md)
- [Evaluation JSONL Samples](training_data/repair_conversations.jsonl)
- [Three-Minute Demo Script](docs/demo_script.md)
- [Final Submission Checklist](docs/submission_checklist.md)
