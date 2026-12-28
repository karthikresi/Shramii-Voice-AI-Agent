from app.database.postgres import PostgresStore
from app.database.mongo import MongoStore
from app.models.schemas import CallResult


class CallingAgent:
    def __init__(self, postgres=None, mongo=None):
        self.postgres = postgres or PostgresStore()
        self.mongo = mongo or MongoStore()

    def simulate(self, customer_id: str, response: str) -> CallResult:
        customer = self.postgres.get_customer(customer_id)
        if not customer:
            raise LookupError(f"Unknown customer: {customer_id}")
        if customer["do_not_call"]:
            return self._finish(customer_id, "do_not_call", response,
                                ["No call placed: customer is on the do-not-call list."],
                                "Do-not-call status prevented the call.")

        text = (response or "").strip()
        lower = text.lower()
        transcript = [
            {"speaker": "agent", "text": f"Hello, may I speak with {customer['name']}?"},
            {"speaker": "customer", "text": text},
        ]
        if lower in {"do not call me again", "do not call", "dnd", "unsubscribe"}:
            status = "do_not_call"
            self.postgres.set_do_not_call(customer_id, True)
            explanation = "Customer requested no further calls."
        elif lower in {"no answer", "noresponse", "none", ""}:
            status = "no_answer"
            explanation = "Customer did not answer."
        elif text == "1":
            status = "confirmed"
            explanation = "Customer pressed 1 and confirmed the appointment."
        elif text == "2":
            status = "cancelled"
            explanation = "Customer pressed 2 and cancelled the appointment."
        elif text == "3":
            status = "reschedule_requested"
            explanation = "Customer pressed 3 and requested rescheduling."
        elif any(part in lower for part in ("not be home", "cannot be home", "can't be home")):
            status = "cancelled"
            explanation = "Customer withdrew the appointment; the visit must not be assigned."
        elif lower.isdigit():
            status = "invalid_response"
            explanation = "Customer pressed an invalid key."
        else:
            status = "invalid_response"
            explanation = "Response could not be matched to a valid call option."

        return self._finish(customer_id, status, response, transcript, explanation)

    def _finish(self, customer_id, status, response, transcript, explanation):
        self.postgres.record_call(customer_id, status, response, transcript)
        human_review = status in {"invalid_response", "do_not_call"}
        document = {
            "customer_id": customer_id,
            "status": status,
            "transcript": transcript,
            "human_review_required": human_review,
            "error": None,
        }
        self.mongo.insert("call_transcripts", document)
        return CallResult(customer_id=customer_id, status=status, transcript=transcript,
                          human_review_required=human_review, explanation=explanation)
