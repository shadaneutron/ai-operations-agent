from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class RegisterIn(BaseModel):
    email: str = Field(min_length=5, max_length=320)
    full_name: str = Field(min_length=2, max_length=160)
    password: str = Field(min_length=8, max_length=128)
    workspace_name: str = Field(min_length=2, max_length=160)

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        value = value.strip().lower()
        if "@" not in value or value.startswith("@") or value.endswith("@"):
            raise ValueError("Enter a valid email address")
        return value


class LoginIn(BaseModel):
    email: str
    password: str


class WorkspaceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    name: str
    slug: str
    role: str = "member"


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    email: str
    full_name: str


class AuthOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut
    workspaces: list[WorkspaceOut]


class RequestIn(BaseModel):
    channel: Literal["manual", "email", "message", "form"] = "manual"
    sender_name: str = Field(default="", max_length=160)
    sender_email: str = Field(default="", max_length=320)
    subject: str = Field(min_length=2, max_length=240)
    body: str = Field(min_length=2, max_length=20000)


class RequestOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    workspace_id: str
    channel: str
    sender_name: str
    sender_email: str
    subject: str
    body: str
    status: str
    category: str
    priority: str
    sentiment: str
    language: str
    confidence: float = 0.0
    urgency_score: float = 0.0
    entities: dict[str, Any]
    created_at: datetime
    updated_at: datetime


class RunStepOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    sequence: int
    kind: str
    title: str
    status: str
    input_data: dict[str, Any]
    output_data: dict[str, Any]
    created_at: datetime


class ApprovalOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    run_id: str
    tool_name: str
    title: str
    payload: dict[str, Any]
    status: str
    result: dict[str, Any]
    created_at: datetime


class RunOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    workspace_id: str
    request_id: str
    status: str
    provider: str
    summary: str
    error: str
    attempts: int
    created_at: datetime
    steps: list[RunStepOut] = []
    approvals: list[ApprovalOut] = []


class TaskIn(BaseModel):
    title: str = Field(min_length=2, max_length=240)
    description: str = ""
    priority: Literal["low", "normal", "high", "urgent"] = "normal"
    due_at: datetime | None = None


class TaskPatch(BaseModel):
    status: Literal["open", "in_progress", "done", "cancelled"] | None = None
    priority: Literal["low", "normal", "high", "urgent"] | None = None
    title: str | None = Field(default=None, min_length=2, max_length=240)
    description: str | None = None


class TaskOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    request_id: str | None
    title: str
    description: str
    status: str
    priority: str
    due_at: datetime | None
    source: str
    created_at: datetime


class DocumentIn(BaseModel):
    title: str = Field(min_length=2, max_length=240)
    source: str = Field(default="manual", max_length=240)
    content: str = Field(min_length=20, max_length=200000)


class DocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    title: str
    source: str
    source_url: str = ""
    fetched_at: datetime | None = None
    content_hash: str = ""
    language: str = ""
    content: str
    created_at: datetime
    chunk_count: int = 0


class SearchHitOut(BaseModel):
    document_id: str
    document_title: str
    chunk_id: str
    content: str
    score: float
    vector_score: float = 0.0
    lexical_score: float = 0.0
    heading: str = ""
    source_url: str = ""
    document_source: str = ""
    fetched_at: datetime | None = None
    char_start: int = 0
    char_end: int = 0
    embedding_provider: str = "hashing"


class RuleIn(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    trigger_category: str = Field(default="", max_length=64)
    trigger_keyword: str = Field(default="", max_length=160)
    action_type: Literal["require_approval", "set_priority", "create_task", "draft_reply"]
    action_value: str = Field(default="", max_length=240)
    enabled: bool = True


class RuleOut(RuleIn):
    model_config = ConfigDict(from_attributes=True)
    id: str
    created_at: datetime


class AuditOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    actor_type: str
    event_type: str
    entity_type: str
    entity_id: str
    details: dict[str, Any]
    created_at: datetime


class MetricsOut(BaseModel):
    requests_total: int
    requests_by_category: dict[str, int]
    runs_total: int
    runs_waiting_approval: int
    approvals_pending: int
    tasks_open: int
    documents_total: int
    documents_chunks: int = 0
    approvals_approved: int = 0
    runs_completed: int = 0
    automation_rules_enabled: int
