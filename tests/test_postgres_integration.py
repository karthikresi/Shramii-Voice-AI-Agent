import os
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest

from app.config import settings
from app.database.postgres import PostgresStore


pytestmark = pytest.mark.skipif(
    os.getenv("SHRAMII_RUN_POSTGRES_INTEGRATION") != "1"
    or not settings.database_url,
    reason="Set SHRAMII_RUN_POSTGRES_INTEGRATION=1 to run rollback-only Neon tests",
)


def test_neon_crud_waiting_and_booking_conflict_roll_back():
    import psycopg
    from psycopg.rows import dict_row

    connection = psycopg.connect(
        settings.database_url,
        connect_timeout=8,
        row_factory=dict_row,
        autocommit=True,
    )
    token = uuid4().hex[:12].upper()
    customer_id = f"IT-C-{token}"
    second_customer_id = f"IT-C2-{token}"
    technician_id = f"IT-T-{token}"
    phone = f"it-{token}@example.invalid"
    second_phone = f"it2-{token}@example.invalid"
    waiting_id = f"IT-W-{token}"
    store = PostgresStore(
        use_mock=False,
        database_url=settings.database_url,
        connection_factory=lambda: connection,
    )
    try:
        connection.execute("BEGIN")
        customer = store.create_customer(customer_id, "Integration Test", phone)
        store.create_customer(second_customer_id, "Integration Test 2", second_phone)
        assert store.get_customer(customer_id)["id"] == customer["id"]

        store.create_technician(
            technician_id, "Integration Technician", ["washing_machine"]
        )
        technician = store.get_technician(technician_id)
        assert technician["id"] == technician_id
        start = datetime.now(timezone.utc) + timedelta(days=1800)
        end = start + timedelta(hours=1)
        first = store.create_visit(
            customer_id,
            technician_id=technician_id,
            start=start,
            end=end,
            slot="Afternoon",
            appliance="washing_machine",
        )
        assert first and first["technician_id"] == technician_id

        second = store.create_visit(
            second_customer_id,
            start=start,
            end=end,
            slot="Afternoon",
        )
        assert store.schedule_visit(
            second["id"], technician_id, start, end
        ) is None

        waiting = store.add_waiting(
            second_customer_id,
            appliance="washing_machine",
            preferred_slot="Afternoon",
            waiting_id=waiting_id,
        )
        assert any(row["id"] == waiting["id"] for row in store.list_waiting())
        store.record_call(customer_id, "cancelled", "2", [])
        replacement = store.fill_waiting_list_for_slot(first["id"])
        assert replacement["customer_id"] == second_customer_id
        assert not next(
            row for row in store.list_waiting() if row["id"] == waiting_id
        )["eligible"]
        first_visit_id = first["id"]
        second_visit_id = second["id"]
        replacement_visit_id = replacement["id"]
    finally:
        connection.rollback()
        connection.close()

    with psycopg.connect(settings.database_url, connect_timeout=8) as verify:
        assert verify.execute(
            "SELECT 1 FROM customers WHERE id = ANY(%s)",
            ([customer_id, second_customer_id],),
        ).fetchone() is None
        assert verify.execute(
            "SELECT 1 FROM technicians WHERE id = %s", (technician_id,)
        ).fetchone() is None
        assert verify.execute(
            "SELECT 1 FROM visits WHERE id = ANY(%s)",
            ([first_visit_id, second_visit_id, replacement_visit_id],),
        ).fetchone() is None
        assert verify.execute(
            "SELECT 1 FROM waiting_list WHERE id = %s", (waiting_id,)
        ).fetchone() is None
        assert verify.execute(
            "SELECT 1 FROM call_responses WHERE customer_id = %s",
            (customer_id,),
        ).fetchone() is None
        assert verify.execute(
            "SELECT 1 FROM technician_schedule WHERE visit_id = ANY(%s)",
            ([first_visit_id, second_visit_id, replacement_visit_id],),
        ).fetchone() is None


def test_postgres_checkpointer_resumes_after_reopening_and_cleans_test_thread():
    from langgraph.checkpoint.postgres import PostgresSaver
    from app.database.mongo import MongoStore
    from app.graph.workflow import ShramiiWorkflow

    thread_id = f"IT-{uuid4().hex}"
    try:
        first_instance = ShramiiWorkflow(
            PostgresStore(use_mock=True),
            MongoStore(use_mock=True),
        )
        paused = first_instance.run(
            "CUST-004",
            call_response="1",
            detail_text="Come sometime after lunch, maybe.",
            thread_id=thread_id,
        )
        assert paused.get("__interrupt__")
        first_instance.close()

        reopened_instance = ShramiiWorkflow(
            PostgresStore(use_mock=True),
            MongoStore(use_mock=True),
        )
        assert reopened_instance.pending_approval(
            "CUST-004", thread_id=thread_id
        )["pending"] is True
        resumed = reopened_instance.resume(
            "CUST-004",
            approved=True,
            thread_id=thread_id,
        )
        assert resumed["human_approved"] is True
        assert resumed["human_review_status"] == "approved"
        reopened_instance.close()
    finally:
        with PostgresSaver.from_conn_string(settings.database_url) as cleanup:
            cleanup.delete_thread(thread_id)
            assert cleanup.get_tuple(
                {"configurable": {"thread_id": thread_id}}
            ) is None
