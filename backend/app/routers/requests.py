from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.agent.executor import process_run
from app.db import get_db
from app.deps import WorkspaceContext, workspace_context
from app.models import AgentRun, IncomingRequest
from app.schemas import RequestIn, RequestOut, RunOut
from app.services.audit import record_audit
from app.services.classifier import classify_request

router = APIRouter(tags=["requests"])


def _request_or_404(db: Session, workspace_id: str, request_id: str) -> IncomingRequest:
    item = db.scalar(
        select(IncomingRequest).where(
            IncomingRequest.id == request_id,
            IncomingRequest.workspace_id == workspace_id,
        )
    )
    if item is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Request not found")
    return item


def _run_or_404(db: Session, workspace_id: str, run_id: str) -> AgentRun:
    run = db.scalar(
        select(AgentRun)
        .options(selectinload(AgentRun.steps), selectinload(AgentRun.approvals))
        .where(AgentRun.id == run_id, AgentRun.workspace_id == workspace_id)
    )
    if run is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Run not found")
    return run


@router.post("/requests", response_model=RequestOut, status_code=status.HTTP_201_CREATED)
def create_request(
    payload: RequestIn,
    context: WorkspaceContext = Depends(workspace_context),
    db: Session = Depends(get_db),
) -> IncomingRequest:
    classification = classify_request(payload.subject, payload.body, payload.sender_email)
    item = IncomingRequest(
        workspace_id=context.workspace.id,
        **payload.model_dump(),
        category=classification.category,
        priority=classification.priority,
        sentiment=classification.sentiment,
        language=classification.language,
        confidence=classification.confidence,
        urgency_score=classification.urgency_score,
        entities=classification.entities,
    )
    db.add(item)
    db.flush()
    record_audit(db, context.workspace.id, "user", context.user.id, "request.created", "request", item.id)
    db.commit()
    db.refresh(item)
    return item


@router.get("/requests", response_model=list[RequestOut])
def list_requests(
    context: WorkspaceContext = Depends(workspace_context),
    db: Session = Depends(get_db),
) -> list[IncomingRequest]:
    return list(
        db.scalars(
            select(IncomingRequest)
            .where(IncomingRequest.workspace_id == context.workspace.id)
            .order_by(IncomingRequest.created_at.desc())
            .limit(100)
        ).all()
    )


@router.get("/requests/{request_id}", response_model=RequestOut)
def get_request(
    request_id: str,
    context: WorkspaceContext = Depends(workspace_context),
    db: Session = Depends(get_db),
) -> IncomingRequest:
    return _request_or_404(db, context.workspace.id, request_id)


@router.post("/requests/{request_id}/runs", response_model=RunOut, status_code=status.HTTP_201_CREATED)
def queue_run(
    request_id: str,
    context: WorkspaceContext = Depends(workspace_context),
    db: Session = Depends(get_db),
) -> AgentRun:
    item = _request_or_404(db, context.workspace.id, request_id)
    run = AgentRun(workspace_id=context.workspace.id, request_id=item.id)
    item.status = "queued"
    db.add(run)
    db.flush()
    record_audit(db, context.workspace.id, "user", context.user.id, "run.queued", "agent_run", run.id)
    db.commit()
    return _run_or_404(db, context.workspace.id, run.id)


@router.get("/runs", response_model=list[RunOut])
def list_runs(
    context: WorkspaceContext = Depends(workspace_context),
    db: Session = Depends(get_db),
) -> list[AgentRun]:
    return list(
        db.scalars(
            select(AgentRun)
            .options(selectinload(AgentRun.steps), selectinload(AgentRun.approvals))
            .where(AgentRun.workspace_id == context.workspace.id)
            .order_by(AgentRun.created_at.desc())
            .limit(100)
        ).all()
    )


@router.get("/runs/{run_id}", response_model=RunOut)
def get_run(
    run_id: str,
    context: WorkspaceContext = Depends(workspace_context),
    db: Session = Depends(get_db),
) -> AgentRun:
    return _run_or_404(db, context.workspace.id, run_id)


@router.post("/runs/{run_id}/process", response_model=RunOut)
def process_queued_run(
    run_id: str,
    context: WorkspaceContext = Depends(workspace_context),
    db: Session = Depends(get_db),
) -> AgentRun:
    run = _run_or_404(db, context.workspace.id, run_id)
    process_run(db, run)
    return _run_or_404(db, context.workspace.id, run_id)
