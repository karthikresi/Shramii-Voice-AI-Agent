import pytest

from app.database.mongo import MongoStore
from app.database.postgres import PostgresStore
from app.graph.workflow import ShramiiWorkflow


def test_human_interrupt_resumes_and_persists_approval():
    mongo = MongoStore(use_mock=True)
    workflow = ShramiiWorkflow(PostgresStore(use_mock=True), mongo)

    paused = workflow.run(
        "CUST-004",
        call_response="1",
        detail_text="Come sometime after lunch, maybe.",
    )
    assert paused.get("__interrupt__")
    assert paused["agent_progress"] == [
        "calling", "detail", "decision", "human_approval_pending"
    ]
    assert paused["extraction_source"] == "deterministic_fallback"
    pending = workflow.pending_approval("CUST-004")
    assert pending["pending"] is True

    resumed = workflow.resume("CUST-004", approved=True)

    assert resumed["human_approved"] is True
    assert resumed["human_review_status"] == "approved"
    assert mongo.find(
        "agent_decision_logs",
        {"human_review_status": "approved"},
    )


def test_resume_requires_pending_approval():
    workflow = ShramiiWorkflow(
        PostgresStore(use_mock=True), MongoStore(use_mock=True)
    )

    with pytest.raises(LookupError, match="No pending human approval"):
        workflow.resume("CUST-004", approved=True)
