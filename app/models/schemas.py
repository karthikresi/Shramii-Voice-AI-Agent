from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field


class Customer(BaseModel):
    id: str
    name: str
    phone: str
    do_not_call: bool = False


class Visit(BaseModel):
    id: str
    customer_id: str
    technician_id: Optional[str] = None
    start: Optional[datetime] = None
    end: Optional[datetime] = None
    status: str = "scheduled"
    slot: Optional[str] = None
    appliance: Optional[str] = None
    urgency: str = "normal"


class Technician(BaseModel):
    id: str
    name: str
    skills: list[str]
    available: bool = True


class RepairDetails(BaseModel):
    appliance: Optional[str] = None
    problem: Optional[str] = None
    landmark: Optional[str] = None
    preferred_time: Optional[str] = None
    language: str = "English"
    urgency: str = "normal"
    missing_fields: list[str] = Field(default_factory=list)
    ambiguous_fields: list[str] = Field(default_factory=list)
    dangerous: bool = False


class CallRequest(BaseModel):
    customer_id: str
    response: str


class CustomerCreate(BaseModel):
    id: str
    name: str
    phone: str
    do_not_call: bool = False


class TechnicianCreate(BaseModel):
    id: str
    name: str
    skills: list[str] = Field(default_factory=list)
    available: bool = True


class VisitCreate(BaseModel):
    customer_id: str
    technician_id: Optional[str] = None
    start: Optional[datetime] = None
    end: Optional[datetime] = None
    slot: Optional[str] = None
    appliance: Optional[str] = None
    urgency: str = "normal"


class WaitingListCreate(BaseModel):
    customer_id: str
    appliance: Optional[str] = None
    preferred_slot: Optional[str] = None
    urgency: str = "normal"
    eligible: bool = True


class CallResult(BaseModel):
    customer_id: str
    status: str
    transcript: list[dict]
    human_review_required: bool = False
    explanation: str


class ScheduleDecision(BaseModel):
    customer_id: str
    visit_id: Optional[str] = None
    technician_id: Optional[str] = None
    start: Optional[datetime] = None
    end: Optional[datetime] = None
    decision: str
    reason: str
    human_review_required: bool = False
