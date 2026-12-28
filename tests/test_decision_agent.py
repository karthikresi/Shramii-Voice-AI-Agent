from app.database.postgres import PostgresStore
from app.database.mongo import MongoStore
from app.agents.decision_agent import DecisionAgent


def test_cancelled_customer_frees_slot_for_eligible_waiting_customer():
    postgres = PostgresStore(use_mock=True)
    postgres.update_visit_status("CUST-001", "cancelled")
    result = DecisionAgent(postgres, MongoStore(use_mock=True)).decide("CUST-001", {})
    assert result["decision"] == "waiting_list_assigned"
    assert result["waiting_customer_id"] == "CUST-011"
    assert next(item for item in postgres.waiting if item["customer_id"] == "CUST-011")["eligible"] is False


def test_scheduler_tries_another_technician_after_overlap():
    postgres = PostgresStore(use_mock=True)
    postgres.update_visit_status("CUST-003", "cancelled")
    visit = {
        "id": "VIS-NEW",
        "customer_id": "CUST-011",
        "technician_id": "TECH-001",
        "start": "2026-12-28T09:30:00+05:30",
        "end": "2026-12-28T10:30:00+05:30",
        "slot": "Morning",
        "appliance": "refrigerator",
        "status": "scheduled",
    }
    postgres.visits.append(visit)

    result = DecisionAgent(postgres, MongoStore(use_mock=True)).decide(
        "CUST-011",
        {"appliance": "refrigerator"},
        visit,
    )

    assert result["decision"] == "scheduled"
    assert visit["technician_id"] == "TECH-003"


def test_burning_smell_escalation():
    result = DecisionAgent(PostgresStore(use_mock=True), MongoStore(use_mock=True)).decide(
        "CUST-002", {"dangerous": True, "urgency": "urgent"}
    )
    assert result["human_review_required"] is True
