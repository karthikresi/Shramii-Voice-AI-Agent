# Final Test Results

## Automated tests

- Default isolated suite: **31 passed, 2 skipped**.
- Opt-in Neon integration suite: **2 passed** against the configured Neon
  database. Both integration tests are gated behind
  `SHRAMII_RUN_POSTGRES_INTEGRATION=1`.
- `pip check`: no broken requirements.
- `python -m compileall -q app tests`: passed.

The Neon CRUD/scheduling test uses unique customer, technician, visit, and
waiting-list IDs inside a database transaction. It verified lookups, insertion,
booking, and overlap rejection, rolled the transaction back, then checked that
the exact test IDs were absent. It did not alter existing business records.

The persistence test ran the real workflow with mocked business adapters and a
PostgreSQL checkpointer. It paused for human review, closed the workflow,
reopened a new workflow instance, read the pending state, resumed approval, and
deleted only its unique checkpoint thread. LangGraph support tables are created
if missing.

The default test suite forces mock adapters and disables model/tracing network
access, so a plain `pytest` run does not write to production databases.

## App checks

- FastAPI `/health`, `/customers`, `/technicians`, `/visits`, `/waiting-list`,
  `/workflow/pending`, `/human-review`, and `/logs` were checked after the
  application restart; database routes use the explicit mode shown by health.
- Streamlit and the FastAPI `/voice` HTML endpoint returned HTTP 200.
- Voice UI tests verify browser recognition support detection, text fallback,
  speech synthesis, and submission to `/workflow/run`.
- Chroma tests verify FAQ persistence/reopen and local deterministic embeddings.

## External services

- OpenAI structured extraction previously returned `OpenAIRateLimitError`.
  Calls are disabled by default; deterministic extraction and local embeddings
  are active. No repeat paid request was made for this completion.
- LangSmith previously returned HTTP 403 Forbidden. Tracing is disabled unless
  an API key is configured and the explicit authorization gate is enabled.
- Atlas insert/readback through the three agent paths was previously verified.
  The current root configuration uses mock mode to avoid new production writes.

## Demo scenario notes

The regular voice/text path runs Call Intake → Detail Collection → deterministic
Scheduling and returns the extraction source plus a decision. Ambiguous requests
interrupt for approval; unsafe appliance symptoms are escalated. The complete
scenario suite uses explicit mock business data, while separate Neon tests above
exercise the real SQL adapter.
