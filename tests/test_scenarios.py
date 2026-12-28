from app.database.postgres import PostgresStore
from app.database.mongo import MongoStore
from app.agents.calling_agent import CallingAgent
from app.agents.detail_agent import DetailCollectionAgent
from app.agents.decision_agent import DecisionAgent
from app.rag.retriever import FAQRetriever


def test_1_invalid_response():
    pg, mongo = PostgresStore(use_mock=True), MongoStore(use_mock=True)
    result = CallingAgent(pg, mongo).simulate("CUST-001", "7")
    assert result.status == "invalid_response"
    assert pg.visits[0]["status"] == "invalid_response"


def test_2_no_answer_skips_details():
    pg, mongo = PostgresStore(use_mock=True), MongoStore(use_mock=True)
    result = CallingAgent(pg, mongo).simulate("CUST-002", "No answer")
    assert result.status == "no_answer"


def test_3_confirm_then_withdraw():
    pg, mongo = PostgresStore(use_mock=True), MongoStore(use_mock=True)
    agent = CallingAgent(pg, mongo)
    agent.simulate("CUST-003", "1")
    result = agent.simulate("CUST-003", "Actually, I will not be home")
    visit = next(v for v in pg.visits if v["customer_id"] == "CUST-003")
    assert result.status == "cancelled"
    assert visit["status"] == "cancelled"


def test_4_ambiguous_time():
    pg, mongo = PostgresStore(use_mock=True), MongoStore(use_mock=True)
    details = DetailCollectionAgent(pg, mongo).collect("CUST-004", "Come sometime after lunch, maybe.")
    assert details.preferred_time is None
    assert "preferred_time" in details.ambiguous_fields


def test_5_occupied_slot():
    pg, mongo = PostgresStore(use_mock=True), MongoStore(use_mock=True)
    occupied = pg.visits[0]
    result = DecisionAgent(pg, mongo).decide(
        "CUST-011",
        {"appliance": "washing machine", "preferred_time": occupied["slot"]},
        {"id": "NEW", "customer_id": "CUST-011", "slot": occupied["slot"], "status": "scheduled"},
    )
    assert result["decision"] == "alternative_needed"


def test_6_burning_smell():
    pg, mongo = PostgresStore(use_mock=True), MongoStore(use_mock=True)
    details = DetailCollectionAgent(pg, mongo).collect("CUST-006", "There is a burning smell.")
    result = DecisionAgent(pg, mongo).decide("CUST-006", details.model_dump())
    assert result["human_review_required"] is True
    assert "unsafe" in result["reason"].lower()


def test_7_unavailable_repair_cost():
    answer = FAQRetriever(use_vector_store=False).answer("How much will the repair cost?")
    assert "unavailable" in answer.lower()
    assert "human review" in answer.lower()


def test_8_do_not_call():
    pg, mongo = PostgresStore(use_mock=True), MongoStore(use_mock=True)
    agent = CallingAgent(pg, mongo)
    result = agent.simulate("CUST-010", "Do not call me again")
    customer = pg.get_customer("CUST-010")
    assert result.status == "do_not_call"
    assert customer["do_not_call"] is True
