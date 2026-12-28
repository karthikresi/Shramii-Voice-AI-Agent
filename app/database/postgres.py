from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
import json
from threading import RLock
from uuid import uuid4

from app.config import settings


class PostgresStoreError(RuntimeError):
    """Raised when a configured PostgreSQL operation cannot be completed."""


class PostgresConflictError(PostgresStoreError):
    """Raised when a PostgreSQL constraint or booking conflict is encountered."""


class _BookingConflict(Exception):
    pass


class PostgresStore:
    """PostgreSQL business store with an explicit local-only mock mode."""

    RELEASED_STATUSES = ("cancelled", "completed")

    def __init__(self, use_mock=None, database_url=None, connection_factory=None):
        self.lock = RLock()
        self._database_url = settings.database_url if database_url is None else database_url
        self.use_mock = (
            bool(use_mock)
            if use_mock is not None
            else settings.mock_mode
        )
        self._connection_factory = connection_factory
        self._mock_customers = self._load("mock_customers.json") if self.use_mock else []
        self._mock_technicians = self._load("mock_technicians.json") if self.use_mock else []
        self._mock_visits = self._load("mock_visits.json") if self.use_mock else []
        self._mock_waiting = self._load("waiting_list.json") if self.use_mock else []
        self.call_responses = []
        self.decisions = []

    @staticmethod
    def _load(name):
        path = Path(__file__).resolve().parents[2] / "data" / name
        if path.exists():
            return json.loads(path.read_text(encoding="utf-8"))
        return []

    @contextmanager
    def _transaction(self):
        if self.use_mock:
            raise PostgresStoreError("SQL is unavailable in explicit mock mode")
        connection = None
        owned = self._connection_factory is None
        try:
            if self._connection_factory is not None:
                connection = self._connection_factory()
            elif self._database_url:
                import psycopg
                from psycopg.rows import dict_row

                connection = psycopg.connect(
                    self._database_url,
                    connect_timeout=8,
                    row_factory=dict_row,
                )
            else:
                raise PostgresStoreError("DATABASE_URL is not configured")
            with connection.transaction():
                yield connection
        except PostgresStoreError:
            raise
        except _BookingConflict:
            raise
        except Exception as exc:
            if type(exc).__name__ in {"UniqueViolation", "ForeignKeyViolation", "CheckViolation"}:
                raise PostgresConflictError(
                    f"PostgreSQL constraint conflict ({type(exc).__name__})"
                ) from exc
            raise PostgresStoreError(
                f"PostgreSQL operation failed ({type(exc).__name__})"
            ) from exc
        finally:
            if owned and connection is not None:
                connection.close()

    @staticmethod
    def _dict(row):
        return dict(row) if row is not None else None

    @property
    def customers(self):
        return self._mock_customers if self.use_mock else self.list_customers()

    @property
    def technicians(self):
        return self._mock_technicians if self.use_mock else self.list_technicians()

    @property
    def visits(self):
        return self._mock_visits if self.use_mock else self.list_visits()

    @property
    def waiting(self):
        return self._mock_waiting if self.use_mock else self.list_waiting()

    def health_check(self):
        if self.use_mock:
            return {"status": "mock", "configured": bool(self._database_url)}
        if not self._database_url:
            return {"status": "not_configured", "configured": False}
        try:
            with self._transaction() as connection:
                connection.execute("SELECT 1")
            return {"status": "connected", "configured": True}
        except PostgresStoreError as exc:
            category = str(exc).rsplit("(", 1)[-1].rstrip(")")
            return {"status": "unavailable", "configured": True, "error": category}

    def list_customers(self):
        if self.use_mock:
            return list(self._mock_customers)
        with self._transaction() as connection:
            rows = connection.execute(
                "SELECT id, name, phone, do_not_call FROM customers ORDER BY id"
            ).fetchall()
            return [self._dict(row) for row in rows]

    def get_customer(self, customer_id):
        if self.use_mock:
            return next((row for row in self._mock_customers if row["id"] == customer_id), None)
        with self._transaction() as connection:
            row = connection.execute(
                "SELECT id, name, phone, do_not_call FROM customers WHERE id = %s",
                (customer_id,),
            ).fetchone()
            return self._dict(row)

    def create_customer(self, customer_id, name, phone, do_not_call=False):
        if self.use_mock:
            if any(row["id"] == customer_id or row["phone"] == phone for row in self._mock_customers):
                raise PostgresStoreError("Customer ID or phone already exists")
            customer = {
                "id": customer_id, "name": name, "phone": phone,
                "do_not_call": do_not_call,
            }
            self._mock_customers.append(customer)
            return dict(customer)
        with self._transaction() as connection:
            row = connection.execute(
                """
                INSERT INTO customers (id, name, phone, do_not_call)
                VALUES (%s, %s, %s, %s)
                RETURNING id, name, phone, do_not_call
                """,
                (customer_id, name, phone, do_not_call),
            ).fetchone()
            return self._dict(row)

    def set_do_not_call(self, customer_id, value=True):
        if self.use_mock:
            with self.lock:
                customer = next(
                    (row for row in self._mock_customers if row["id"] == customer_id),
                    None,
                )
                if customer:
                    customer["do_not_call"] = value
                return customer
        with self._transaction() as connection:
            row = connection.execute(
                """
                UPDATE customers SET do_not_call = %s
                WHERE id = %s
                RETURNING id, name, phone, do_not_call
                """,
                (value, customer_id),
            ).fetchone()
            return self._dict(row)

    def update_visit_status(self, customer_id, status, appliance=None, urgency=None):
        if self.use_mock:
            with self.lock:
                for visit in self._mock_visits:
                    if visit["customer_id"] == customer_id:
                        visit["status"] = status
                        if appliance:
                            visit["appliance"] = appliance
                        if urgency:
                            visit["urgency"] = urgency
                        return dict(visit)
            return None
        with self._transaction() as connection:
            row = connection.execute(
                """
                WITH target AS (
                    SELECT id FROM visits
                    WHERE customer_id = %s
                    ORDER BY start_time DESC NULLS LAST, id DESC
                    LIMIT 1 FOR UPDATE
                )
                UPDATE visits AS v
                SET status = %s,
                    appliance = COALESCE(%s, v.appliance),
                    urgency = COALESCE(%s, v.urgency)
                FROM target
                WHERE v.id = target.id
                RETURNING v.id, v.customer_id, v.technician_id,
                          v.start_time AS start, v.end_time AS end,
                          v.status, v.slot, v.appliance, v.urgency
                """,
                (customer_id, status, appliance, urgency),
            ).fetchone()
            if status == "cancelled" and row:
                connection.execute(
                    "UPDATE visits SET start_time = NULL, end_time = NULL WHERE id = %s",
                    (row["id"],),
                )
            elif status == "completed" and row:
                connection.execute(
                    "DELETE FROM technician_schedule WHERE visit_id = %s",
                    (row["id"],),
                )
                connection.execute(
                    """
                    UPDATE visits SET technician_id = NULL,
                                      start_time = NULL, end_time = NULL
                    WHERE id = %s
                    """,
                    (row["id"],),
                )
            return self._dict(row)

    def record_call(self, customer_id, status, response, transcript):
        if self.use_mock:
            with self.lock:
                row = {
                    "customer_id": customer_id,
                    "status": status,
                    "response": response,
                    "transcript": transcript,
                    "created_at": datetime.now().isoformat(),
                }
                self.call_responses.append(row)
                if status != "do_not_call":
                    self.update_visit_status(customer_id, status)
                return row
        from psycopg.types.json import Jsonb

        with self._transaction() as connection:
            row = connection.execute(
                """
                INSERT INTO call_responses (customer_id, status, response, transcript)
                VALUES (%s, %s, %s, %s)
                RETURNING id, customer_id, status, response, transcript, created_at
                """,
                (customer_id, status, response, Jsonb(transcript)),
            ).fetchone()
            if status != "do_not_call":
                updated_visit = self._update_visit_status(
                    connection, customer_id, status
                )
                if status == "cancelled" and updated_visit:
                    connection.execute(
                        "UPDATE visits SET start_time = NULL, end_time = NULL WHERE id = %s",
                        (updated_visit["id"],),
                    )
                elif status == "completed" and updated_visit:
                    connection.execute(
                        "DELETE FROM technician_schedule WHERE visit_id = %s",
                        (updated_visit["id"],),
                    )
                    connection.execute(
                        """
                        UPDATE visits SET technician_id = NULL,
                                          start_time = NULL, end_time = NULL
                        WHERE id = %s
                        """,
                        (updated_visit["id"],),
                    )
            return self._dict(row)

    @staticmethod
    def _update_visit_status(connection, customer_id, status, appliance=None, urgency=None):
        return connection.execute(
            """
            WITH target AS (
                SELECT id FROM visits
                WHERE customer_id = %s
                ORDER BY start_time DESC NULLS LAST, id DESC
                LIMIT 1 FOR UPDATE
            )
            UPDATE visits AS v
            SET status = %s,
                appliance = COALESCE(%s, v.appliance),
                urgency = COALESCE(%s, v.urgency)
            FROM target
            WHERE v.id = target.id
            RETURNING v.id, v.customer_id, v.technician_id,
                      v.start_time AS start, v.end_time AS end,
                      v.status, v.slot, v.appliance, v.urgency
            """,
            (customer_id, status, appliance, urgency),
        ).fetchone()

    def list_visits(self):
        if self.use_mock:
            return list(self._mock_visits)
        with self._transaction() as connection:
            rows = connection.execute(
                """
                SELECT v.id, v.customer_id, c.name AS customer_name,
                       v.technician_id, t.name AS technician_name,
                       v.start_time AS start, v.end_time AS "end",
                       v.status, v.slot, v.appliance, v.urgency
                FROM visits AS v
                JOIN customers AS c ON c.id = v.customer_id
                LEFT JOIN technicians AS t ON t.id = v.technician_id
                ORDER BY v.start_time NULLS LAST, v.id
                """
            ).fetchall()
            return [self._dict(row) for row in rows]

    def get_visit_for_customer(self, customer_id):
        if self.use_mock:
            return next(
                (row for row in reversed(self._mock_visits)
                 if row["customer_id"] == customer_id),
                None,
            )
        with self._transaction() as connection:
            row = connection.execute(
                """
                SELECT id, customer_id, technician_id,
                       start_time AS start, end_time AS "end",
                       status, slot, appliance, urgency
                FROM visits
                WHERE customer_id = %s
                ORDER BY start_time DESC NULLS LAST, id DESC
                LIMIT 1
                """,
                (customer_id,),
            ).fetchone()
            return self._dict(row)

    def list_technicians(self):
        if self.use_mock:
            return list(self._mock_technicians)
        with self._transaction() as connection:
            rows = connection.execute(
                "SELECT id, name, skills, available FROM technicians ORDER BY id"
            ).fetchall()
            return [self._dict(row) for row in rows]

    def get_technician(self, technician_id):
        if self.use_mock:
            return next(
                (row for row in self._mock_technicians if row["id"] == technician_id),
                None,
            )
        with self._transaction() as connection:
            row = connection.execute(
                "SELECT id, name, skills, available FROM technicians WHERE id = %s",
                (technician_id,),
            ).fetchone()
            return self._dict(row)

    def create_technician(self, technician_id, name, skills, available=True):
        if self.use_mock:
            if any(row["id"] == technician_id for row in self._mock_technicians):
                raise PostgresConflictError("Technician ID already exists")
            row = {
                "id": technician_id, "name": name,
                "skills": list(skills), "available": available,
            }
            self._mock_technicians.append(row)
            return dict(row)
        with self._transaction() as connection:
            row = connection.execute(
                """
                INSERT INTO technicians (id, name, skills, available)
                VALUES (%s, %s, %s, %s)
                RETURNING id, name, skills, available
                """,
                (technician_id, name, skills, available),
            ).fetchone()
            return self._dict(row)

    def is_technician_available(self, technician_id, start, end, exclude_visit_id=None):
        if self.use_mock:
            technician = next(
                (row for row in self._mock_technicians if row["id"] == technician_id),
                None,
            )
            if not technician or not technician["available"]:
                return False
            for visit in self._mock_visits:
                if visit.get("id") == exclude_visit_id:
                    continue
                if visit.get("technician_id") != technician_id:
                    continue
                if visit.get("status") in self.RELEASED_STATUSES:
                    continue
                existing_start, existing_end = self._mock_interval(visit)
                if existing_start and existing_end and start < existing_end and end > existing_start:
                    return False
            return True
        with self._transaction() as connection:
            row = connection.execute(
                """
                SELECT t.available
                   AND NOT EXISTS (
                       SELECT 1 FROM visits AS v
                       WHERE v.technician_id = t.id
                         AND v.id IS DISTINCT FROM %s
                         AND v.status NOT IN ('cancelled', 'completed')
                         AND v.start_time < %s AND v.end_time > %s
                   )
                   AND NOT EXISTS (
                       SELECT 1 FROM technician_schedule AS s
                       WHERE s.technician_id = t.id
                         AND s.visit_id IS DISTINCT FROM %s
                         AND s.start_time < %s AND s.end_time > %s
                   ) AS available
                FROM technicians AS t
                WHERE t.id = %s
                """,
                (exclude_visit_id, end, start, exclude_visit_id, end, start, technician_id),
            ).fetchone()
            return bool(row and row["available"])

    def create_visit(
        self,
        customer_id,
        technician_id=None,
        start=None,
        end=None,
        status="scheduled",
        slot=None,
        appliance=None,
        urgency="normal",
        visit_id=None,
    ):
        visit_id = visit_id or f"VIS-{uuid4().hex[:12].upper()}"
        if self.use_mock:
            if any(row["id"] == visit_id for row in self._mock_visits):
                raise PostgresStoreError("Visit ID already exists")
            row = {
                "id": visit_id,
                "customer_id": customer_id,
                "technician_id": None,
                "start": start.isoformat() if isinstance(start, datetime) else start,
                "end": end.isoformat() if isinstance(end, datetime) else end,
                "status": status,
                "slot": slot,
                "appliance": appliance,
                "urgency": urgency,
            }
            self._mock_visits.append(row)
            if technician_id and start and end:
                if not self.schedule_visit(visit_id, technician_id, start, end):
                    self._mock_visits.remove(row)
                    return None
                return next(item for item in self._mock_visits if item["id"] == visit_id)
            return dict(row)
        with self._transaction() as connection:
            connection.execute(
                """
                INSERT INTO visits
                    (id, customer_id, technician_id, start_time, end_time,
                     status, slot, appliance, urgency)
                VALUES (%s, %s, NULL, %s, %s, %s, %s, %s, %s)
                """,
                (visit_id, customer_id, start, end, status, slot, appliance, urgency),
            )
            if technician_id and start and end:
                try:
                    row = self._assign_visit(
                        connection, visit_id, technician_id, start, end
                    )
                except _BookingConflict:
                    raise PostgresConflictError("Technician is unavailable for that time")
                if row is None:
                    raise PostgresConflictError("Technician is unavailable for that time")
                return row
            return self._select_visit(connection, visit_id)

    @staticmethod
    def _select_visit(connection, visit_id):
        return connection.execute(
            """
            SELECT id, customer_id, technician_id, start_time AS start,
                   end_time AS "end", status, slot, appliance, urgency
            FROM visits WHERE id = %s
            """,
            (visit_id,),
        ).fetchone()

    def schedule_visit(self, visit_id, technician_id, start, end):
        if self.use_mock:
            start_dt, end_dt = self._parse_datetime(start), self._parse_datetime(end)
            if not start_dt or not end_dt or start_dt >= end_dt:
                return None
            visit = next((row for row in self._mock_visits if row["id"] == visit_id), None)
            technician = self.get_technician(technician_id)
            appliance = (visit.get("appliance") or "").replace(" ", "_") if visit else ""
            if (
                not visit
                or not technician
                or not technician["available"]
                or (appliance and appliance not in technician["skills"])
            ):
                return None
            if not self.is_technician_available(
                technician_id, start_dt, end_dt, exclude_visit_id=visit_id
            ):
                return None
            visit.update(
                technician_id=technician_id,
                start=start_dt.isoformat(),
                end=end_dt.isoformat(),
                status="confirmed",
            )
            return dict(visit)
        try:
            with self._transaction() as connection:
                return self._assign_visit(connection, visit_id, technician_id, start, end)
        except _BookingConflict:
            return None

    def _assign_visit(self, connection, visit_id, technician_id, start, end):
        start = self._parse_datetime(start)
        end = self._parse_datetime(end)
        if not start or not end or start >= end:
            raise PostgresStoreError("Visit start and end must be valid and ordered")

        visit = connection.execute(
            "SELECT id, appliance FROM visits WHERE id = %s FOR UPDATE",
            (visit_id,),
        ).fetchone()
        if not visit:
            return None
        connection.execute(
            "SELECT pg_advisory_xact_lock(hashtext(%s)::bigint)",
            (technician_id,),
        )
        technician = connection.execute(
            "SELECT id, skills FROM technicians WHERE id = %s AND available FOR UPDATE",
            (technician_id,),
        ).fetchone()
        appliance = (visit["appliance"] or "").replace(" ", "_")
        if not technician or (
            appliance and appliance not in technician["skills"]
        ):
            raise _BookingConflict

        conflicts = connection.execute(
            """
            SELECT 1 FROM visits
            WHERE technician_id = %s
              AND id <> %s
              AND status NOT IN ('cancelled', 'completed')
              AND start_time < %s AND end_time > %s
            FOR UPDATE
            """,
            (technician_id, visit_id, end, start),
        ).fetchone()
        schedule_conflict = connection.execute(
            """
            SELECT 1 FROM technician_schedule AS s
            WHERE s.technician_id = %s AND s.visit_id <> %s
              AND s.start_time < %s AND s.end_time > %s
            FOR UPDATE
            """,
            (technician_id, visit_id, end, start),
        ).fetchone()
        if conflicts or schedule_conflict:
            raise _BookingConflict

        row = connection.execute(
            """
            UPDATE visits
            SET technician_id = %s, start_time = %s, end_time = %s, status = 'confirmed'
            WHERE id = %s
            RETURNING id, customer_id, technician_id, start_time AS start,
                      end_time AS "end", status, slot, appliance, urgency
            """,
            (technician_id, start, end, visit_id),
        ).fetchone()
        connection.execute("DELETE FROM technician_schedule WHERE visit_id = %s", (visit_id,))
        connection.execute(
            """
            INSERT INTO technician_schedule (technician_id, visit_id, start_time, end_time)
            VALUES (%s, %s, %s, %s)
            """,
            (technician_id, visit_id, start, end),
        )
        return self._dict(row)

    def list_waiting(self):
        if self.use_mock:
            return list(self._mock_waiting)
        with self._transaction() as connection:
            rows = connection.execute(
                """
                SELECT w.id, w.customer_id, c.name, w.appliance,
                       w.preferred_slot, w.urgency, w.eligible
                FROM waiting_list AS w
                JOIN customers AS c ON c.id = w.customer_id
                ORDER BY w.eligible DESC,
                         CASE WHEN w.urgency = 'high' THEN 0 ELSE 1 END,
                         w.id
                """
            ).fetchall()
            return [self._dict(row) for row in rows]

    def add_waiting(self, customer_id, appliance=None, preferred_slot=None,
                    urgency="normal", eligible=True, waiting_id=None):
        waiting_id = waiting_id or f"WAIT-{uuid4().hex[:12].upper()}"
        if self.use_mock:
            row = {
                "id": waiting_id, "customer_id": customer_id, "appliance": appliance,
                "preferred_slot": preferred_slot, "urgency": urgency,
                "eligible": eligible,
            }
            self._mock_waiting.append(row)
            return dict(row)
        with self._transaction() as connection:
            row = connection.execute(
                """
                INSERT INTO waiting_list
                    (id, customer_id, appliance, preferred_slot, urgency, eligible)
                VALUES (%s, %s, %s, %s, %s, %s)
                RETURNING id, customer_id, appliance, preferred_slot, urgency, eligible
                """,
                (waiting_id, customer_id, appliance, preferred_slot, urgency, eligible),
            ).fetchone()
            return self._dict(row)

    def fill_waiting_list_for_slot(self, cancelled_visit_id):
        if self.use_mock:
            return None
        with self._transaction() as connection:
            cancelled = connection.execute(
                """
                SELECT v.id, COALESCE(v.technician_id, s.technician_id) AS technician_id,
                       COALESCE(v.start_time, s.start_time) AS start_time,
                       COALESCE(v.end_time, s.end_time) AS end_time,
                       v.slot, v.appliance
                FROM visits AS v
                LEFT JOIN technician_schedule AS s ON s.visit_id = v.id
                WHERE v.id = %s AND v.status = 'cancelled'
                FOR UPDATE OF v
                """,
                (cancelled_visit_id,),
            ).fetchone()
            if (
                not cancelled or not cancelled["technician_id"]
                or not cancelled["start_time"] or not cancelled["end_time"]
            ):
                return None
            waiting_rows = connection.execute(
                """
                SELECT id, customer_id, appliance, preferred_slot, urgency
                FROM waiting_list
                WHERE eligible
                  AND (preferred_slot IS NULL OR preferred_slot = %s)
                  AND (appliance IS NULL OR appliance = %s)
                ORDER BY CASE WHEN urgency = 'high' THEN 0 ELSE 1 END, id
                FOR UPDATE SKIP LOCKED
                """,
                (cancelled["slot"], cancelled["appliance"]),
            ).fetchall()
            for waiting in waiting_rows:
                technician = connection.execute(
                    """
                    SELECT skills FROM technicians
                    WHERE id = %s AND available
                    """,
                    (cancelled["technician_id"],),
                ).fetchone()
                if not technician:
                    connection.execute(
                        "DELETE FROM technician_schedule WHERE visit_id = %s",
                        (cancelled_visit_id,),
                    )
                    return None
                appliance = waiting["appliance"] or cancelled["appliance"]
                if appliance and appliance.replace(" ", "_") not in technician["skills"]:
                    continue
                try:
                    with connection.transaction():
                        connection.execute(
                            "DELETE FROM technician_schedule WHERE visit_id = %s",
                            (cancelled_visit_id,),
                        )
                        replacement_id = f"VIS-{uuid4().hex[:12].upper()}"
                        connection.execute(
                            """
                            INSERT INTO visits
                                (id, customer_id, status, slot, appliance, urgency)
                            VALUES (%s, %s, 'scheduled', %s, %s, %s)
                            """,
                            (
                                replacement_id, waiting["customer_id"],
                                cancelled["slot"], appliance, waiting["urgency"],
                            ),
                        )
                        scheduled = self._assign_visit(
                            connection,
                            replacement_id,
                            cancelled["technician_id"],
                            cancelled["start_time"],
                            cancelled["end_time"],
                        )
                        connection.execute(
                            "UPDATE waiting_list SET eligible = FALSE WHERE id = %s",
                            (waiting["id"],),
                        )
                        return scheduled
                except _BookingConflict:
                    continue
            connection.execute(
                "DELETE FROM technician_schedule WHERE visit_id = %s",
                (cancelled_visit_id,),
            )
            return None

    @staticmethod
    def _parse_datetime(value):
        if isinstance(value, datetime):
            return value
        if not value:
            return None
        try:
            return datetime.fromisoformat(value)
        except (TypeError, ValueError):
            return None

    @classmethod
    def _mock_interval(cls, visit):
        return (
            cls._parse_datetime(visit.get("start")),
            cls._parse_datetime(visit.get("end")),
        )
