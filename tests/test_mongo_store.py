import pytest
from fastapi import HTTPException

from app.api import routes
from app.database.mongo import MongoStore, MongoStoreError
from app.rag.retriever import FAQRetriever


class FakeCollection:
    def __init__(self):
        self.documents = []
        self.fail_reads = False

    def insert_one(self, document):
        self.documents.append(dict(document))

    def find(self, query):
        if self.fail_reads:
            raise RuntimeError("simulated database outage")
        return [
            dict(document, _id="fake-id")
            for document in self.documents
            if all(self._value(document, key) == expected
                   for key, expected in query.items())
        ]

    @staticmethod
    def _value(document, path):
        value = document
        for key in path.split("."):
            if not isinstance(value, dict):
                return None
            value = value.get(key)
        return value


class FakeDatabase:
    def __init__(self):
        self.collections = {}

    def __getitem__(self, name):
        return self.collections.setdefault(name, FakeCollection())


class FakeAdmin:
    def __init__(self, should_fail=False):
        self.should_fail = should_fail

    def command(self, name):
        if self.should_fail:
            raise RuntimeError("simulated connection failure")
        assert name == "ping"


class FakeMongoClient:
    def __init__(self, database=None, should_fail=False):
        self.admin = FakeAdmin(should_fail)
        self.database = database or FakeDatabase()

    def __getitem__(self, name):
        return self.database


def test_review_record_survives_fresh_store_instance():
    client = FakeMongoClient()
    writer = MongoStore(client=client)
    writer.insert("agent_decision_logs", {
        "customer_id": "CUST-006",
        "human_review_required": True,
        "decision": "escalated",
    })

    reader = MongoStore(client=FakeMongoClient(database=client.database))
    records = reader.find("agent_decision_logs", {"human_review_required": True})

    assert len(records) == 1
    assert records[0]["customer_id"] == "CUST-006"
    assert "_id" not in records[0]
    assert reader.collections["agent_decision_logs"] == []


def test_human_review_returns_empty_cases_when_no_records(monkeypatch):
    monkeypatch.setattr(routes, "mongo", MongoStore(client=FakeMongoClient()))
    assert routes.human_review() == {"cases": []}


def test_human_review_reads_all_persisted_review_collections(monkeypatch):
    client = FakeMongoClient()
    store = MongoStore(client=client)
    store.insert("call_transcripts", {
        "customer_id": "CUST-001",
        "human_review_required": True,
        "status": "invalid_response",
    })
    store.insert("extracted_customer_details", {
        "customer_id": "CUST-002",
        "human_review_required": True,
    })
    store.insert("agent_decision_logs", {
        "customer_id": "CUST-003",
        "workflow_decision": {"human_review_required": True},
    })
    monkeypatch.setattr(
        routes,
        "mongo",
        MongoStore(client=FakeMongoClient(database=client.database)),
    )

    response = routes.human_review()

    assert {case["customer_id"] for case in response["cases"]} == {
        "CUST-001", "CUST-002", "CUST-003"
    }


def test_database_read_error_is_reported_as_service_unavailable(monkeypatch):
    client = FakeMongoClient()
    store = MongoStore(client=client)
    client.database["call_transcripts"].fail_reads = True
    monkeypatch.setattr(routes, "mongo", store)

    with pytest.raises(HTTPException) as error:
        routes.human_review()

    assert error.value.status_code == 503


def test_logs_endpoint_reads_database_records_from_a_fresh_store(monkeypatch):
    client = FakeMongoClient()
    writer = MongoStore(client=client)
    writer.insert("call_transcripts", {"customer_id": "CUST-009", "status": "confirmed"})
    monkeypatch.setattr(
        routes,
        "mongo",
        MongoStore(client=FakeMongoClient(database=client.database)),
    )

    result = routes.logs()

    assert result["call_transcripts"][0]["customer_id"] == "CUST-009"


def test_unavailable_rag_answer_is_written_to_human_review(monkeypatch):
    mongo = MongoStore(use_mock=True)
    monkeypatch.setattr(routes, "mongo", mongo)
    monkeypatch.setattr(routes, "retriever", FAQRetriever(use_vector_store=False))

    response = routes.rag_query({"query": "How much will the repair cost?"})

    assert response["human_review_required"] is True
    records = mongo.find("agent_decision_logs", {"case_type": "rag_question"})
    assert len(records) == 1
    assert records[0]["decision"] == "human_review"


def test_configured_connection_failure_does_not_fall_back_to_incomplete_memory(caplog):
    store = MongoStore(client=FakeMongoClient(should_fail=True))

    assert store.db is None
    with pytest.raises(MongoStoreError, match="configured but unavailable"):
        store.find("agent_decision_logs", {"human_review_required": True})
    with pytest.raises(MongoStoreError, match="configured but unavailable"):
        store.insert("agent_decision_logs", {"customer_id": "CUST-004"})
    assert "simulated connection failure" not in caplog.text
