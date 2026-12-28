from typing import Any, Optional, TypedDict


class WorkflowState(TypedDict, total=False):
    customer_id: str
    call_response: str
    detail_text: str
    call_result: dict
    details: dict
    decision: dict
    human_approved: bool
    human_review_status: str
    thread_id: str
    agent_progress: list[str]
    extraction_source: str
    error: Optional[str]
    rag_answer: Optional[str]
