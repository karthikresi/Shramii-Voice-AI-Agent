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
- LangSmith workflow runs appeared during final verification. Confirm the
  successful and failed run statuses from the actual LangSmith trace pages
  before treating both required trace artifacts as complete.
- Atlas insert/readback through the three agent paths was previously verified.
  The current root configuration uses mock mode to avoid new production writes.

## Demo scenario notes

The regular voice/text path runs Call Intake → Detail Collection → deterministic
Scheduling and returns the extraction source plus a decision. Ambiguous requests
interrupt for approval; unsafe appliance symptoms are escalated. The complete
scenario suite uses explicit mock business data, while separate Neon tests above
exercise the real SQL adapter.


## Required assignment scenarios

The eight required scenarios are implemented in
`tests/test_scenarios.py`. Their expected outcomes are:

| # | Input / scenario | Expected result verified by test |
|---|---|---|
| 1 | Customer presses invalid key `7` | `invalid_response` is recorded; visit status is invalid. |
| 2 | Customer does not answer | `no_answer` is recorded. |
| 3 | Customer presses `1`, then says they will not be home | Appointment is changed to `cancelled`. |
| 4 | Customer says “Come sometime after lunch, maybe” | Preferred time remains unset and is marked ambiguous. |
| 5 | Customer requests an occupied slot | Decision is `alternative_needed`; the occupied slot is not double-booked. |
| 6 | Customer reports a burning smell | Decision requires human review and is escalated as unsafe. |
| 7 | Customer asks for a repair cost not available in the FAQ | Agent reports that the price is unavailable and directs the request to human review. |
| 8 | Customer says “Do not call me again” | `do_not_call` is recorded and the customer's opt-out flag is set. |

These are automated scenario tests using isolated mock business data. They
demonstrate expected behavior; they are not evidence of live telephony calls.
The JSONL file at
`training_data/repair_conversations.jsonl` contains 10 bilingual evaluation
examples. It is sample/evaluation data, not a claim that a model was fine-tuned.
