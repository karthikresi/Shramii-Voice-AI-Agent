import re
import logging
from app.config import settings
from app.database.mongo import MongoStore
from app.database.postgres import PostgresStore
from app.models.schemas import RepairDetails

logger = logging.getLogger(__name__)


class DetailCollectionAgent:
    DANGEROUS_TERMS = (
        "burning smell", "smoke", "sparking", "sparks", "gas leak", "electric shock",
        "जल रहा", "धुआं", "स्मोक", "शॉर्ट सर्किट"
    )

    def __init__(self, postgres=None, mongo=None):
        self.postgres = postgres or PostgresStore()
        self.mongo = mongo or MongoStore()

    def _extract_with_openai(self, text: str) -> RepairDetails | None:
        if not settings.openai_api_key or not settings.openai_enabled:
            return None
        try:
            from langchain_openai import ChatOpenAI

            model = ChatOpenAI(
                model="gpt-4o-mini",
                api_key=settings.openai_api_key,
                temperature=0,
            )
            extractor = model.with_structured_output(RepairDetails)
            prompt = (
                "Extract only repair information stated by the customer. "
                "Never invent missing values. Support Hindi and English. "
                "Set missing_fields and ambiguous_fields explicitly. "
                "Set dangerous=true for burning smell, smoke, sparks, gas leak, "
                "electric shock or other immediate safety hazards.\n\n"
                f"Customer text: {text}"
            )
            return extractor.invoke(prompt)
        except Exception as exc:
            logger.warning(
                "OpenAI extraction unavailable; using deterministic fallback (%s)",
                type(exc).__name__,
            )
            return None

    def collect(self, customer_id: str, natural_language: str) -> RepairDetails:
        details, _ = self.collect_with_source(customer_id, natural_language)
        return details

    def collect_with_source(self, customer_id: str, natural_language: str):
        text = (natural_language or "").strip()
        model_details = self._extract_with_openai(text)
        if model_details is not None:
            details = model_details
            self.postgres.update_visit_status(
                customer_id,
                "human_review" if details.dangerous else "scheduled",
                appliance=details.appliance,
                urgency=details.urgency,
            )
            self.mongo.insert("extracted_customer_details", {
                "customer_id": customer_id,
                "extracted": details.model_dump(),
                "source_text": text,
                "human_review_required": details.dangerous or bool(details.ambiguous_fields),
            })
            return details, "openai"
        lower = text.lower()
        language = "Hindi" if re.search(r"[ऀ-ॿ]", text) else "English"

        appliance = None
        for name, aliases in {
            "washing machine": ("washing machine", "washer", "वाशिंग मशीन"),
            "refrigerator": ("refrigerator", "fridge", "फ्रिज"),
            "microwave": ("microwave", "microwave oven"),
            "dishwasher": ("dishwasher", "डिशवॉशर"),
            "air conditioner": ("air conditioner", "ac", "एसी"),
        }.items():
            if any(alias in lower for alias in aliases):
                appliance = name
                break

        problem = None
        if appliance:
            problem = text

        preferred_time = None
        ambiguous_fields = []
        for slot, aliases in {
            "Morning": ("morning", "सुबह"),
            "Afternoon": ("afternoon", "दोपहर"),
            "Evening": ("evening", "शाम"),
        }.items():
            if any(alias in lower for alias in aliases):
                preferred_time = slot
                break
        if any(term in lower for term in ("after lunch", "maybe", "sometime", "कभी")):
            preferred_time = None
            ambiguous_fields.append("preferred_time")

        dangerous = any(term in lower for term in self.DANGEROUS_TERMS)
        urgency = "urgent" if dangerous else "normal"
        missing = [name for name, value in (
            ("appliance", appliance), ("problem", problem),
            ("landmark", None), ("preferred_time", preferred_time),
        ) if value is None]

        details = RepairDetails(
            appliance=appliance,
            problem=problem,
            landmark=None,
            preferred_time=preferred_time,
            language=language,
            urgency=urgency,
            missing_fields=missing,
            ambiguous_fields=ambiguous_fields,
            dangerous=dangerous,
        )
        self.postgres.update_visit_status(customer_id, "human_review" if dangerous else "scheduled",
                                          appliance=appliance, urgency=urgency)
        self.mongo.insert("extracted_customer_details", {
            "customer_id": customer_id,
            "extracted": details.model_dump(),
            "source_text": text,
            "human_review_required": dangerous or bool(ambiguous_fields),
        })
        return details, "deterministic_fallback"
