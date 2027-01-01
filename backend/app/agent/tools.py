from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Literal

from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.models import CustomerNote, FollowUp, IncomingRequest, Task
from app.services.documents import search_documents

ToolPolicy = Literal["auto", "approval"]


class SearchDocumentsInput(BaseModel):
    query: str = Field(min_length=2)
    limit: int = Field(default=4, ge=1, le=10)
    preferred_sources: list[str] = Field(default_factory=list, max_length=6)


class CreateTaskInput(BaseModel):
    title: str = Field(min_length=2, max_length=240)
    description: str = ""
    priority: str = "normal"
    due_at: str | None = None


class DraftReplyInput(BaseModel):
    channel: str = "email"
    subject: str
    body: str
    recipient: str = ""


class ScheduleFollowUpInput(BaseModel):
    title: str
    scheduled_for: str


class CustomerNoteInput(BaseModel):
    customer_key: str
    note: str


@dataclass(frozen=True)
class ToolDefinition:
    name: str
    description: str
    policy: ToolPolicy
    input_model: type[BaseModel]


TOOL_REGISTRY: dict[str, ToolDefinition] = {
    "search_documents": ToolDefinition(
        "search_documents", "Search workspace documents and return cited chunks.", "auto", SearchDocumentsInput
    ),
    "create_task": ToolDefinition("create_task", "Create an internal follow-up task.", "auto", CreateTaskInput),
    "draft_reply": ToolDefinition(
        "draft_reply", "Prepare an external customer reply for human approval.", "approval", DraftReplyInput
    ),
    "schedule_follow_up": ToolDefinition(
        "schedule_follow_up", "Schedule an internal follow-up reminder.", "auto", ScheduleFollowUpInput
    ),
    "add_customer_note": ToolDefinition(
        "add_customer_note", "Attach an internal note to a customer record.", "auto", CustomerNoteInput
    ),
}


def execute_tool(
    db: Session,
    *,
    workspace_id: str,
    request: IncomingRequest,
    tool_name: str,
    payload: dict,
) -> dict:
    definition = TOOL_REGISTRY[tool_name]
    data = definition.input_model.model_validate(payload)

    if tool_name == "search_documents":
        assert isinstance(data, SearchDocumentsInput)
        hits = search_documents(db, workspace_id, data.query, data.limit, tuple(data.preferred_sources))
        return {"hits": hits, "count": len(hits)}

    if tool_name == "create_task":
        assert isinstance(data, CreateTaskInput)
        task = Task(
            workspace_id=workspace_id,
            request_id=request.id,
            title=data.title,
            description=data.description,
            priority=data.priority,
            due_at=_parse_datetime(data.due_at),
            source="agent",
        )
        db.add(task)
        db.flush()
        return {"task_id": task.id, "title": task.title, "status": task.status}

    if tool_name == "draft_reply":
        assert isinstance(data, DraftReplyInput)
        # Approval means the draft is ready for a person to send. This project
        # deliberately does not pretend to deliver email without an integration.
        return {"draft_status": "approved_ready_to_send", "channel": data.channel, "recipient": data.recipient}

    if tool_name == "schedule_follow_up":
        assert isinstance(data, ScheduleFollowUpInput)
        follow_up = FollowUp(
            workspace_id=workspace_id,
            request_id=request.id,
            title=data.title,
            scheduled_for=_parse_datetime(data.scheduled_for) or datetime.now(UTC) + timedelta(days=1),
        )
        db.add(follow_up)
        db.flush()
        return {"follow_up_id": follow_up.id, "scheduled_for": follow_up.scheduled_for.isoformat()}

    if tool_name == "add_customer_note":
        assert isinstance(data, CustomerNoteInput)
        note = CustomerNote(
            workspace_id=workspace_id,
            customer_key=data.customer_key,
            note=data.note,
            source_request_id=request.id,
        )
        db.add(note)
        db.flush()
        return {"note_id": note.id, "customer_key": note.customer_key}

    raise ValueError(f"Unknown tool: {tool_name}")


def _parse_datetime(value: str | None) -> datetime | None:
    if not value:
        return None
    parsed = datetime.fromisoformat(value)
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)
