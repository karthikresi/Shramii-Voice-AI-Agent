# Assignment Status

## PASS

- Existing six-table Neon schema is used directly for PostgreSQL customer,
  technician, visit, call-response, and waiting-list operations.
- Technician booking checks overlaps inside a transaction with an advisory
  lock; a live rollback-only integration test confirmed overlapping bookings
  are rejected.
- A live integration test created synthetic customer, technician, visit, and
  waiting-list rows inside a transaction, verified lookup/scheduling, rolled
  back, and confirmed those identifiers were absent afterward.
- The PostgreSQL-backed LangGraph checkpointer paused an approval, was closed
  and reopened in a fresh workflow instance, resumed approval, and cleaned up
  only its unique test thread.
- Browser voice console uses native SpeechRecognition and speechSynthesis when
  supported, submits transcription to the existing three-agent workflow, shows
  agent progress, and provides a text-entry fallback.
- Chroma retrieval works with local deterministic embeddings; unsupported
  questions safely escalate.
- MongoDB persistence through agent paths was previously verified against
  Atlas; the current explicit demo mode uses in-memory Mongo data to prevent
  production writes.
- FastAPI reports integration status without credentials and fails closed for
  unavailable live databases.

## MOCK / FALLBACK

- Root `.env` currently selects explicit demo mode. Customer, technician, visit,
  and waiting-list examples come from local JSON; health labels PostgreSQL and
  MongoDB as `mock`.
- OpenAI calls are disabled pending quota recovery. Detail collection reports
  `deterministic_fallback`; Chroma uses deterministic local embeddings.
- LangSmith workflow runs appeared during final verification. The evidence
  still needs a final check that one screenshot shows a successful run and
  another shows a genuinely failed run.
- Browser speech recognition depends on browser support and microphone
  permission; typed input is the fallback.

## NOT VERIFIED / EXTERNAL LIMITATIONS

- OpenAI structured extraction and OpenAI embeddings: previous requests returned
  `OpenAIRateLimitError`; no further paid requests were made for this completion.
- The successful and failed LangSmith trace screenshots have not been
  independently reviewed in this chat; confirm both statuses before submission.
- Microphone recognition was not tested with an actual device/browser permission.
- Real telephone integration is not implemented; the browser simulation is the
  delivered interface.

## Demo

Launch FastAPI and Streamlit using the commands in [README.md](../README.md).
Click **Open voice console**, select a sample customer, speak or type a repair
request, submit it, show the three agents and decision, then use **Speak last
response**. The app is a browser voice/text simulation, not a phone assistant.


## Submission evidence

- Repository: https://github.com/karthikresi/Shramii-Voice-AI-Agent
- Three-minute demo: https://drive.google.com/file/d/1xTSm3e6o8CGkWBC2s49XJ3t3VbNmBoMp/view?usp=sharing
- LangSmith: workflow runs were observed during final verification. Attach one
  successful and one genuinely failed trace screenshot (or disclose the
  limitation if a failed run cannot be produced).
