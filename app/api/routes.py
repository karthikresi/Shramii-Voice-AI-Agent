from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, HTTPException
from fastapi.responses import HTMLResponse

from app.config import settings
from app.database.mongo import MongoStore, MongoStoreError
from app.database.postgres import (
    PostgresConflictError,
    PostgresStore,
    PostgresStoreError,
)
from app.graph.workflow import ShramiiWorkflow
from app.models.schemas import (
    CallRequest,
    CustomerCreate,
    TechnicianCreate,
    VisitCreate,
    WaitingListCreate,
)
from app.rag.retriever import FAQRetriever

router = APIRouter()
postgres = PostgresStore()
mongo = MongoStore(use_mock=settings.mock_mode)
workflow = ShramiiWorkflow(postgres, mongo)
retriever = FAQRetriever()


def _database_unavailable(exc):
    raise HTTPException(
        status_code=503,
        detail="A required database service is unavailable",
    ) from exc


@router.get("/health")
def health():
    pg_status = postgres.health_check()
    mongo_status = mongo.health_check()
    healthy = all(
        item["status"] in {"connected", "mock"}
        for item in (pg_status, mongo_status)
    )
    return {
        "status": "ok" if healthy else "degraded",
        "mock_mode": postgres.use_mock,
        "integrations": {
            "postgres": pg_status,
            "mongodb": mongo_status,
            "openai": (
                "enabled" if settings.openai_enabled else "deterministic_fallback"
            ),
            "rag": {
                "retrieval": retriever.mode,
                "embeddings": retriever.embedding_provider,
            },
            "langsmith": (
                "enabled"
                if settings.langsmith_tracing
                else "disabled_until_authorized"
            ),
            "workflow_checkpoint": workflow.checkpoint_status,
        },
    }


@router.get("/customers")
def customers():
    try:
        return postgres.list_customers()
    except PostgresStoreError as exc:
        _database_unavailable(exc)


@router.post("/customers", status_code=201)
def create_customer(customer: CustomerCreate):
    try:
        return postgres.create_customer(**customer.model_dump())
    except PostgresConflictError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except PostgresStoreError as exc:
        _database_unavailable(exc)


@router.get("/technicians")
def technicians():
    try:
        return postgres.list_technicians()
    except PostgresStoreError as exc:
        _database_unavailable(exc)


@router.post("/technicians", status_code=201)
def create_technician(technician: TechnicianCreate):
    try:
        return postgres.create_technician(**technician.model_dump())
    except PostgresConflictError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except PostgresStoreError as exc:
        _database_unavailable(exc)


@router.get("/visits")
def visits():
    try:
        return postgres.list_visits()
    except PostgresStoreError as exc:
        _database_unavailable(exc)


@router.post("/visits", status_code=201)
def create_visit(visit: VisitCreate):
    if bool(visit.start) != bool(visit.end):
        raise HTTPException(status_code=422, detail="start and end must be provided together")
    try:
        created = postgres.create_visit(**visit.model_dump())
        if created is None:
            raise HTTPException(status_code=409, detail="Technician is unavailable")
        return created
    except PostgresConflictError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except PostgresStoreError as exc:
        _database_unavailable(exc)


@router.post("/calls/simulate")
def simulate_call(request: CallRequest):
    try:
        return workflow.calling.simulate(
            request.customer_id, request.response
        ).model_dump()
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except (PostgresStoreError, MongoStoreError) as exc:
        _database_unavailable(exc)


@router.post("/workflow/run")
def run_workflow(payload: dict):
    customer_id = payload.get("customer_id")
    if not customer_id:
        raise HTTPException(status_code=422, detail="customer_id is required")
    try:
        return workflow.run(
            customer_id,
            payload.get("call_response", ""),
            payload.get("detail_text", ""),
            payload.get("human_approved", False),
            payload.get("thread_id"),
        )
    except (PostgresStoreError, MongoStoreError, RuntimeError) as exc:
        _database_unavailable(exc)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail="Customer or visit was not found") from exc


@router.post("/workflow/approve")
def approve(payload: dict):
    customer_id = payload.get("customer_id")
    if not customer_id:
        raise HTTPException(status_code=422, detail="customer_id is required")
    try:
        return workflow.resume(
            customer_id,
            bool(payload.get("approved", True)),
            payload.get("thread_id"),
        )
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except (PostgresStoreError, MongoStoreError, RuntimeError) as exc:
        _database_unavailable(exc)


@router.get("/workflow/pending")
def pending_workflow(customer_id: str, thread_id: str | None = None):
    try:
        return workflow.pending_approval(customer_id, thread_id)
    except (PostgresStoreError, RuntimeError) as exc:
        _database_unavailable(exc)


@router.get("/schedule/tomorrow")
def tomorrow_schedule():
    try:
        return {"schedule": postgres.list_visits()}
    except PostgresStoreError as exc:
        _database_unavailable(exc)


@router.get("/waiting-list")
def waiting_list():
    try:
        return postgres.list_waiting()
    except PostgresStoreError as exc:
        _database_unavailable(exc)


@router.post("/waiting-list", status_code=201)
def add_waiting_list_entry(entry: WaitingListCreate):
    try:
        return postgres.add_waiting(**entry.model_dump())
    except PostgresConflictError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except PostgresStoreError as exc:
        _database_unavailable(exc)


@router.get("/human-review")
def human_review():
    try:
        call_rows = mongo.find("call_transcripts", {"human_review_required": True})
        detail_rows = mongo.find("extracted_customer_details", {"human_review_required": True})
        decision_rows = mongo.find("agent_decision_logs", {"human_review_required": True})
        workflow_decision_rows = mongo.find(
            "agent_decision_logs",
            {"workflow_decision.human_review_required": True},
        )
    except MongoStoreError as exc:
        raise HTTPException(
            status_code=503,
            detail="Human-review records are temporarily unavailable",
        ) from exc

    cases = call_rows + detail_rows + decision_rows + workflow_decision_rows
    unique_cases = {
        (
            row.get("customer_id"),
            row.get("timestamp"),
            row.get("status"),
            row.get("decision"),
        ): row
        for row in cases
    }
    return {"cases": list(unique_cases.values())}


@router.get("/logs")
def logs():
    try:
        return {
            "call_transcripts": mongo.find("call_transcripts"),
            "details": mongo.find("extracted_customer_details"),
            "decisions": mongo.find("agent_decision_logs"),
        }
    except MongoStoreError as exc:
        raise HTTPException(
            status_code=503,
            detail="Agent logs are temporarily unavailable",
        ) from exc


@router.post("/rag/query")
def rag_query(payload: dict):
    query = payload.get("query", "").strip()
    if not query:
        raise HTTPException(status_code=422, detail="query is required")
    documents = retriever.retrieve(query)
    answer = retriever.answer(query, retrieved_documents=documents)
    human_review_required = (
        "unavailable" in answer.lower() or "not available" in answer.lower()
    )
    if human_review_required:
        try:
            mongo.insert("agent_decision_logs", {
                "case_id": f"RAG-{uuid4().hex}",
                "customer_id": payload.get("customer_id"),
                "case_type": "rag_question",
                "question": query,
                "answer": answer,
                "decision": "human_review",
                "reason": "The answer was not available in the retrieved knowledge base.",
                "human_review_required": True,
            })
        except MongoStoreError as exc:
            _database_unavailable(exc)
    return {
        "query": query,
        "answer": answer,
        "retrieved_documents": documents,
        "human_review_required": human_review_required,
    }


@router.get("/voice", response_class=HTMLResponse)
def voice_console():
    page = Path(__file__).resolve().parents[2] / "frontend" / "voice.html"
    return HTMLResponse(page.read_text(encoding="utf-8"))
