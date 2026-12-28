from app.database.postgres import PostgresStore
from app.database.mongo import MongoStore
from app.agents.calling_agent import CallingAgent


def test_invalid_key():
    postgres, mongo = PostgresStore(use_mock=True), MongoStore(use_mock=True)
    result = CallingAgent(postgres, mongo).simulate("CUST-001", "7")
    assert result.status == "invalid_response"
    assert postgres.visits[0]["status"] == "invalid_response"


def test_no_answer():
    postgres, mongo = PostgresStore(use_mock=True), MongoStore(use_mock=True)
    result = CallingAgent(postgres, mongo).simulate("CUST-002", "No answer")
    assert result.status == "no_answer"


def test_confirmation_withdrawal():
    postgres, mongo = PostgresStore(use_mock=True), MongoStore(use_mock=True)
    agent = CallingAgent(postgres, mongo)
    assert agent.simulate("CUST-003", "1").status == "confirmed"
    result = agent.simulate("CUST-003", "Actually, I will not be home")
    assert result.status == "cancelled"
    visit = next(v for v in postgres.visits if v["customer_id"] == "CUST-003")
    assert visit["status"] == "cancelled"
