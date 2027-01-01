from collections import Counter

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.agent.executor import decide_approval
from app.db import get_db
from app.deps import WorkspaceContext, workspace_context
from app.models import AgentRun, Approval, AuditEvent, AutomationRule, Document, DocumentChunk, IncomingRequest, Task
from app.schemas import (
    ApprovalOut,
    AuditOut,
    DocumentIn,
    DocumentOut,
    MetricsOut,
    RuleIn,
    RuleOut,
    SearchHitOut,
    TaskIn,
    TaskOut,
    TaskPatch,
)
from app.services.audit import record_audit
from app.services.documents import ingest_document, search_documents

router = APIRouter(tags=["operations"])


@router.get("/approvals", response_model=list[ApprovalOut])
def list_approvals(
    context: WorkspaceContext = Depends(workspace_context),
    db: Session = Depends(get_db),
) -> list[Approval]:
    return list(
        db.scalars(
            select(Approval)
            .where(Approval.workspace_id == context.workspace.id)
            .order_by(Approval.created_at.desc())
            .limit(100)
        ).all()
    )


def _decide(approval_id: str, approved: bool, context: WorkspaceContext, db: Session) -> Approval:
    approval = db.scalar(
        select(Approval).where(
            Approval.id == approval_id,
            Approval.workspace_id == context.workspace.id,
        )
    )
    if approval is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Approval not found")
    return decide_approval(db, approval, approved=approved, user_id=context.user.id)


@router.post("/approvals/{approval_id}/approve", response_model=ApprovalOut)
def approve(
    approval_id: str,
    context: WorkspaceContext = Depends(workspace_context),
    db: Session = Depends(get_db),
) -> Approval:
    return _decide(approval_id, True, context, db)


@router.post("/approvals/{approval_id}/reject", response_model=ApprovalOut)
def reject(
    approval_id: str,
    context: WorkspaceContext = Depends(workspace_context),
    db: Session = Depends(get_db),
) -> Approval:
    return _decide(approval_id, False, context, db)


@router.get("/tasks", response_model=list[TaskOut])
def list_tasks(
    context: WorkspaceContext = Depends(workspace_context),
    db: Session = Depends(get_db),
) -> list[Task]:
    return list(
        db.scalars(
            select(Task).where(Task.workspace_id == context.workspace.id).order_by(Task.created_at.desc()).limit(100)
        ).all()
    )


@router.post("/tasks", response_model=TaskOut, status_code=status.HTTP_201_CREATED)
def create_task(
    payload: TaskIn,
    context: WorkspaceContext = Depends(workspace_context),
    db: Session = Depends(get_db),
) -> Task:
    task = Task(workspace_id=context.workspace.id, source="manual", **payload.model_dump())
    db.add(task)
    db.commit()
    db.refresh(task)
    return task


@router.patch("/tasks/{task_id}", response_model=TaskOut)
def patch_task(
    task_id: str,
    payload: TaskPatch,
    context: WorkspaceContext = Depends(workspace_context),
    db: Session = Depends(get_db),
) -> Task:
    task = db.scalar(select(Task).where(Task.id == task_id, Task.workspace_id == context.workspace.id))
    if task is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Task not found")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(task, field, value)
    db.commit()
    db.refresh(task)
    return task


@router.get("/documents", response_model=list[DocumentOut])
def list_documents(
    context: WorkspaceContext = Depends(workspace_context),
    db: Session = Depends(get_db),
) -> list[DocumentOut]:
    documents = db.scalars(
        select(Document).where(Document.workspace_id == context.workspace.id).order_by(Document.created_at.desc())
    ).all()
    return [
        DocumentOut(
            id=document.id,
            title=document.title,
            source=document.source,
            source_url=document.source_url,
            fetched_at=document.fetched_at,
            content_hash=document.content_hash,
            language=document.language,
            content=document.content,
            created_at=document.created_at,
            chunk_count=len(document.chunks),
        )
        for document in documents
    ]


@router.post("/documents", response_model=DocumentOut, status_code=status.HTTP_201_CREATED)
def create_document(
    payload: DocumentIn,
    context: WorkspaceContext = Depends(workspace_context),
    db: Session = Depends(get_db),
) -> DocumentOut:
    document = ingest_document(db, context.workspace.id, payload.title, payload.source, payload.content)
    record_audit(db, context.workspace.id, "user", context.user.id, "document.ingested", "document", document.id)
    db.commit()
    db.refresh(document)
    return DocumentOut(
        id=document.id,
        title=document.title,
        source=document.source,
        source_url=document.source_url,
        fetched_at=document.fetched_at,
        content_hash=document.content_hash,
        language=document.language,
        content=document.content,
        created_at=document.created_at,
        chunk_count=len(document.chunks),
    )


@router.get("/documents/search", response_model=list[SearchHitOut])
def search_workspace_documents(
    q: str = Query(min_length=2),
    context: WorkspaceContext = Depends(workspace_context),
    db: Session = Depends(get_db),
) -> list[dict]:
    return search_documents(db, context.workspace.id, q)


@router.get("/rules", response_model=list[RuleOut])
def list_rules(
    context: WorkspaceContext = Depends(workspace_context),
    db: Session = Depends(get_db),
) -> list[AutomationRule]:
    return list(
        db.scalars(
            select(AutomationRule)
            .where(AutomationRule.workspace_id == context.workspace.id)
            .order_by(AutomationRule.created_at.desc())
        ).all()
    )


@router.post("/rules", response_model=RuleOut, status_code=status.HTTP_201_CREATED)
def create_rule(
    payload: RuleIn,
    context: WorkspaceContext = Depends(workspace_context),
    db: Session = Depends(get_db),
) -> AutomationRule:
    rule = AutomationRule(workspace_id=context.workspace.id, **payload.model_dump())
    db.add(rule)
    db.commit()
    db.refresh(rule)
    return rule


@router.patch("/rules/{rule_id}", response_model=RuleOut)
def patch_rule(
    rule_id: str,
    payload: RuleIn,
    context: WorkspaceContext = Depends(workspace_context),
    db: Session = Depends(get_db),
) -> AutomationRule:
    rule = db.scalar(
        select(AutomationRule).where(
            AutomationRule.id == rule_id,
            AutomationRule.workspace_id == context.workspace.id,
        )
    )
    if rule is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Rule not found")
    for field, value in payload.model_dump().items():
        setattr(rule, field, value)
    db.commit()
    db.refresh(rule)
    return rule


@router.delete("/rules/{rule_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_rule(
    rule_id: str,
    context: WorkspaceContext = Depends(workspace_context),
    db: Session = Depends(get_db),
) -> None:
    rule = db.scalar(
        select(AutomationRule).where(
            AutomationRule.id == rule_id,
            AutomationRule.workspace_id == context.workspace.id,
        )
    )
    if rule is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Rule not found")
    db.delete(rule)
    db.commit()


@router.get("/audit-events", response_model=list[AuditOut])
def list_audit_events(
    context: WorkspaceContext = Depends(workspace_context),
    db: Session = Depends(get_db),
) -> list[AuditEvent]:
    return list(
        db.scalars(
            select(AuditEvent)
            .where(AuditEvent.workspace_id == context.workspace.id)
            .order_by(AuditEvent.created_at.desc())
            .limit(100)
        ).all()
    )


@router.get("/metrics", response_model=MetricsOut)
def metrics(
    context: WorkspaceContext = Depends(workspace_context),
    db: Session = Depends(get_db),
) -> MetricsOut:
    workspace_id = context.workspace.id
    categories = db.scalars(select(IncomingRequest.category).where(IncomingRequest.workspace_id == workspace_id)).all()

    def count(model, *conditions) -> int:
        return int(db.scalar(select(func.count()).select_from(model).where(*conditions)) or 0)

    return MetricsOut(
        requests_total=len(categories),
        requests_by_category=dict(Counter(categories)),
        runs_total=count(AgentRun, AgentRun.workspace_id == workspace_id),
        runs_waiting_approval=count(
            AgentRun, AgentRun.workspace_id == workspace_id, AgentRun.status == "waiting_approval"
        ),
        approvals_pending=count(Approval, Approval.workspace_id == workspace_id, Approval.status == "pending"),
        tasks_open=count(Task, Task.workspace_id == workspace_id, Task.status.in_(["open", "in_progress"])),
        documents_total=count(Document, Document.workspace_id == workspace_id),
        documents_chunks=count(DocumentChunk, DocumentChunk.workspace_id == workspace_id),
        approvals_approved=count(Approval, Approval.workspace_id == workspace_id, Approval.status == "approved"),
        runs_completed=count(AgentRun, AgentRun.workspace_id == workspace_id, AgentRun.status == "completed"),
        automation_rules_enabled=count(
            AutomationRule,
            AutomationRule.workspace_id == workspace_id,
            AutomationRule.enabled.is_(True),
        ),
    )
