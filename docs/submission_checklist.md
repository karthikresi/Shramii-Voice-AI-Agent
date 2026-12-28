# Shramii Voice AI Agent — Final Submission Checklist

## 1. Code Repository

- [ ] Repository is accessible to the evaluator.
- [ ] README contains project overview and setup instructions.
- [ ] `.env` and private credentials are excluded.
- [ ] `.env.example` contains placeholders only.
- [ ] Application source code and required dependencies are committed.

Repository: https://github.com/karthikresi/Shramii-Voice-AI-Agent

## 2. Three-Minute Demo Video

- [ ] Show the Streamlit dashboard.
- [ ] Demonstrate a customer repair request through voice or text.
- [ ] Show Calling, Detail Collection, and Decision workflow steps.
- [ ] Demonstrate an ambiguous request and human approval.
- [ ] Show the FAQ/RAG feature and integration health status.
- [ ] Explain the current mock/demo configuration honestly.
- [ ] Keep the recording approximately three minutes.

## 3. LangSmith Traces

- [ ] Resolve the LangSmith authorization issue.
- [ ] Enable tracing only after verifying access.
- [ ] Execute a normal repair-request workflow.
- [ ] Execute a separate human-review workflow.
- [ ] Verify both runs appear in LangSmith.
- [ ] Save two genuine trace URLs or screenshots.

Do not submit fabricated trace evidence. If access remains unavailable, document the blocker and inform the evaluator.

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
