from app.database.postgres import PostgresStore
from app.database.mongo import MongoStore
from app.agents.detail_agent import DetailCollectionAgent


def test_ambiguous_time():
    details = DetailCollectionAgent(PostgresStore(use_mock=True), MongoStore(use_mock=True)).collect(
        "CUST-001", "Come sometime after lunch, maybe."
    )
    assert details.preferred_time is None
    assert "preferred_time" in details.ambiguous_fields


def test_burning_smell_escalates():
    details = DetailCollectionAgent(PostgresStore(use_mock=True), MongoStore(use_mock=True)).collect(
        "CUST-002", "There is a burning smell coming from my appliance."
    )
    assert details.dangerous is True
    assert details.urgency == "urgent"


def test_extraction_reports_deterministic_provider_in_mock_mode():
    agent = DetailCollectionAgent(PostgresStore(use_mock=True), MongoStore(use_mock=True))

    details, source = agent.collect_with_source(
        "CUST-001", "Washing machine is not draining"
    )

    assert details.appliance == "washing machine"
    assert source == "deterministic_fallback"
