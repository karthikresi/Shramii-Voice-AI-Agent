from datetime import datetime, time, timedelta
from app.database.postgres import PostgresStore
from app.database.mongo import MongoStore


SLOT_TIMES = {
    "Morning": ("09:00", "10:00"),
    "Late Morning": ("11:00", "12:00"),
    "Afternoon": ("13:00", "14:00"),
    "Evening": ("15:00", "16:00"),
}


class DecisionAgent:
    def __init__(self, postgres=None, mongo=None):
        self.postgres = postgres or PostgresStore()
        self.mongo = mongo or MongoStore()

    def decide(self, customer_id, details=None, visit=None, call_status=None):
        details = details or {}
        document_fields = {}
        danger = details.get("dangerous") or details.get("urgency") == "urgent"
        ambiguous = bool(details.get("ambiguous_fields"))
        if call_status in {"no_answer", "invalid_response", "do_not_call"}:
            decision = "not_scheduled"
            reason = "Customer did not answer, gave an invalid response, or opted out."
        elif danger:
            decision = "escalated"
            reason = "Potentially unsafe appliance issue requires human review."
        elif ambiguous:
            decision = "human_review"
            reason = "The preferred time is ambiguous and must be clarified."
        else:
            visit = visit or self.postgres.get_visit_for_customer(customer_id)
            if not visit:
                slot = details.get("preferred_time")
                if slot not in SLOT_TIMES:
                    slot = "Afternoon"
                start, end = self._visit_interval({}, slot)
                visit = self.postgres.create_visit(
                    customer_id,
                    start=start,
                    end=end,
                    slot=slot,
                    appliance=details.get("appliance"),
                    urgency=details.get("urgency", "normal"),
                )
                if not visit:
                    decision = "not_scheduled"
                    reason = "A new visit could not be created for this customer."
                    self._persist(customer_id, decision, reason)
                    return {"customer_id": customer_id, "decision": decision, "reason": reason,
                            "human_review_required": False}

            if visit.get("status") == "cancelled":
                replacement = self._fill_freed_slot(visit)
                if replacement:
                    decision = "waiting_list_assigned"
                    reason = (
                        f"Freed slot was assigned to waiting-list customer "
                        f"{replacement['customer_id']}."
                    )
                    document_fields = {
                        "waiting_visit_id": replacement["id"],
                        "waiting_customer_id": replacement["customer_id"],
                    }
                else:
                    decision = "not_scheduled"
                    reason = "The cancelled visit freed its slot; no eligible waiting-list customer matched."
            elif visit.get("status") in {"no_answer", "invalid_response", "do_not_call"}:
                decision = "not_scheduled"
                reason = "Customer has not answered, gave an invalid response, or opted out."
            else:
                slot = visit.get("slot") or details.get("preferred_time")
                if slot not in SLOT_TIMES:
                    slot = "Afternoon"
                requested = self._visit_interval(visit, slot)
                eligible_technicians = self._eligible_technicians(visit, details)
                scheduled = None
                for technician in eligible_technicians:
                    if not self.postgres.is_technician_available(
                        technician["id"], requested[0], requested[1],
                        exclude_visit_id=visit["id"],
                    ):
                        continue
                    scheduled = self.postgres.schedule_visit(
                        visit["id"], technician["id"], requested[0], requested[1]
                    )
                    if scheduled:
                        break
                if scheduled is None:
                    if eligible_technicians:
                        decision = "alternative_needed"
                        reason = "All eligible technicians are occupied in the requested time; an alternative is required."
                    else:
                        decision = "human_review"
                        reason = "No eligible available technician was found."
                        self.postgres.update_visit_status(
                            customer_id, "human_review",
                            appliance=details.get("appliance"),
                            urgency=details.get("urgency"),
                        )
                else:
                    decision = "scheduled"
                    reason = f"Deterministic rules assigned the visit to {scheduled.get('technician_id')}."
                    document_fields = {
                        "visit_id": scheduled["id"],
                        "technician_id": scheduled["technician_id"],
                        "start": scheduled.get("start"),
                        "end": scheduled.get("end"),
                    }

        self._persist(customer_id, decision, reason, document_fields)
        return {
            "customer_id": customer_id,
            "decision": decision,
            "reason": reason,
            "human_review_required": decision in {
                "escalated", "human_review", "alternative_needed"
            },
            **document_fields,
        }

    def _persist(self, customer_id, decision, reason, fields=None):
        document = {
            "customer_id": customer_id,
            "decision": decision,
            "reason": reason,
            "human_review_required": decision in {
                "escalated", "human_review", "alternative_needed"
            },
        }
        document.update(fields or {})
        self.mongo.insert("agent_decision_logs", document)

    def _eligible_technicians(self, visit, details):
        appliance = (
            details.get("appliance") or visit.get("appliance") or ""
        ).replace(" ", "_")
        technicians = [
            technician for technician in self.postgres.list_technicians()
            if technician["available"]
            and (not appliance or appliance in technician["skills"])
        ]
        if visit.get("technician_id"):
            technicians.sort(key=lambda tech: tech["id"] != visit["technician_id"])
        return technicians

    def _visit_interval(self, visit, slot):
        start = self._parse_time(visit.get("start"))
        end = self._parse_time(visit.get("end"))
        if start and end:
            return start, end
        slot = slot if slot in SLOT_TIMES else "Afternoon"
        day = start.date() if start else self._schedule_day()
        start_text, end_text = SLOT_TIMES[slot]
        tzinfo = start.tzinfo if start else datetime.now().astimezone().tzinfo
        start_at = datetime.combine(day, time.fromisoformat(start_text), tzinfo=tzinfo)
        end_at = datetime.combine(day, time.fromisoformat(end_text), tzinfo=tzinfo)
        return start_at, end_at

    def _schedule_day(self):
        if not self.postgres.use_mock:
            return datetime.now().astimezone().date() + timedelta(days=1)
        scheduled_starts = [
            parsed.date()
            for visit in self.postgres.list_visits()
            if (parsed := self._parse_time(visit.get("start"))) is not None
        ]
        return min(scheduled_starts) if scheduled_starts else datetime.now().date()

    @staticmethod
    def _parse_time(value):
        if not value:
            return None
        if isinstance(value, datetime):
            return value
        try:
            return datetime.fromisoformat(value)
        except (TypeError, ValueError):
            return None

    def _fill_freed_slot(self, visit):
        if not self.postgres.use_mock:
            return self.postgres.fill_waiting_list_for_slot(visit["id"])
        slot = visit.get("slot")
        appliance = (visit.get("appliance") or "").replace(" ", "_")
        ordered_waiting = sorted(
            self.postgres.waiting,
            key=lambda item: item.get("urgency") != "high",
        )
        with self.postgres.lock:
            for waiting in ordered_waiting:
                if not waiting.get("eligible", True):
                    continue
                if waiting.get("preferred_slot") and waiting["preferred_slot"] != slot:
                    continue
                waiting_appliance = (waiting.get("appliance") or "").replace(" ", "_")
                if appliance and waiting_appliance != appliance:
                    continue
                technician = next(
                    (
                        tech for tech in self.postgres.list_technicians()
                        if tech["id"] == visit.get("technician_id")
                        and tech["available"]
                        and (not waiting_appliance or waiting_appliance in tech["skills"])
                    ),
                    None,
                )
                if not technician:
                    continue
                replacement = {
                    "id": f"VIS-{waiting['id']}",
                    "customer_id": waiting["customer_id"],
                    "technician_id": technician["id"],
                    "start": visit.get("start"),
                    "end": visit.get("end"),
                    "status": "scheduled",
                    "slot": slot,
                    "appliance": waiting.get("appliance"),
                    "urgency": waiting.get("urgency", "normal"),
                }
                start, end = self._parse_time(replacement["start"]), self._parse_time(replacement["end"])
                if not start or not end or not self.postgres.is_technician_available(
                    technician["id"], start, end, exclude_visit_id=replacement["id"]
                ):
                    continue
                self.postgres.visits.append(replacement)
                waiting["eligible"] = False
                return replacement
        return None
