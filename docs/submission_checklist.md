# Shramii Voice AI Agent — Final Submission Checklist

## 1. Code Repository

- [ ] Repository is accessible to the evaluator.
- [ ] README contains project overview and setup instructions.
- [ ] `.env` and private credentials are excluded.
- [ ] `.env.example` contains placeholders only.
- [ ] Application source code and required dependencies are committed.

Repository: https://github.com/karthikresi/Shramii-Voice-AI-Agent

Demo video: https://drive.google.com/file/d/1xTSm3e6o8CGkWBC2s49XJ3t3VbNmBoMp/view?usp=sharing

## 2. Three-Minute Demo Video

- [x] Demo video recorded and uploaded to Google Drive.
- [ ] Show the Streamlit dashboard in the recording.
- [ ] Demonstrate a customer repair request through voice or text.
- [ ] Show Calling, Detail Collection, and Decision workflow steps.
- [ ] Demonstrate an ambiguous request and human approval.
- [ ] Show the FAQ/RAG feature and integration health status.
- [ ] Explain the current mock/demo configuration honestly.
- [ ] Keep the recording approximately three minutes.

## 3. LangSmith Traces

- [x] LangSmith workflow runs appeared during final verification.
- [ ] Confirm one run is marked successful and save its trace URL/screenshot.
- [ ] Confirm a separate run is genuinely marked failed and save its trace URL/screenshot.
- [ ] Attach both genuine trace screenshots or links to the submission.

Do not treat an ordinary handled test case as a failed trace unless LangSmith
actually marks the run as failed. Do not submit fabricated evidence. If a
failed run cannot be produced, disclose that limitation to the evaluator.

## 4. Architecture and Integration

- [ ] `docs/flow_diagram.md`
- [ ] `docs/integration_architecture.md`
- [ ] Explain the three agents and conditional routing.
- [ ] Explain LangGraph checkpointing and human approval.
- [ ] Explain PostgreSQL, MongoDB, and Chroma responsibilities.
- [ ] Clearly distinguish live integrations from demo mocks and fallbacks.

## 5. Testing and Evaluation Data

- [ ] `docs/test_results.md`
- [ ] Eight mandatory assignment scenarios are documented.
- [ ] Each scenario has execution evidence and a verified status.
- [ ] `training_data/repair_conversations.jsonl` contains exactly ten valid JSONL records.
- [ ] JSONL records cover English/Hindi, confirmation, cancellation, rescheduling, ambiguity, and appliance problems.
- [ ] Do not report unexecuted scenarios as passed.

## 6. Final Review

- [ ] README links to the flow diagram and sample data.
- [ ] Demo video is saved and ready to share.
- [ ] Two genuine LangSmith traces are attached, or the access limitation is disclosed.
- [ ] All submission links open correctly.
- [ ] Be ready to explain the implementation, tests, integrations, and limitations during the 20-minute review.
