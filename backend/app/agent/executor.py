from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agent.llm import DraftProvider
from app.agent.planner import build_plan, matching_rules
from app.agent.tools import TOOL_REGISTRY, execute_tool
from app.models import AgentRun, Approval, AutomationRule, IncomingRequest, RunStep
from app.services.audit import record_audit
from app.services.classifier import classify_request

MAX_ATTEMPTS = 3

# Retrieval prior: a classified telecom category points at the policy pages
# that govern it, so citations come from the right source document.
CATEGORY_PREFERRED_SOURCES = {
    "eshop_orders": ("eshop-terms-conditions",),
    "vodafone_cash": ("vodafone-cash", "vodafone-cash-transfer-fees"),
    "home_internet": ("home-dsl",),
    "mobile_bundles": ("vodafone-flex",),
    "account_services": ("vodafone-service-center", "call-us-ar", "call-us-en"),
    "network": ("call-us-ar", "call-us-en", "roaming-management"),
    "billing": ("eshop-terms-conditions", "website-terms-conditions"),
}


def _add_step(
    db: Session,
    run: AgentRun,
    sequence: int,
    kind: str,
    title: str,
    input_data: dict,
    output_data: dict,
    status: str = "completed",
) -> RunStep:
    step = RunStep(
        run_id=run.id,
        sequence=sequence,
        kind=kind,
        title=title,
        status=status,
        input_data=input_data,
        output_data=output_data,
    )
    db.add(step)
    db.flush()
    return step


def process_run(db: Session, run: AgentRun) -> AgentRun:
    if run.status in {"completed", "waiting_approval", "running"}:
        return run

    request = db.get(IncomingRequest, run.request_id)
    if request is None:
        run.status = "failed"
        run.error = "Source request no longer exists"
        db.commit()
        return run

    run.status = "running"
    run.attempts += 1
    run.started_at = datetime.now(UTC)
    run.error = ""
    request.status = "processing"
    db.flush()

    try:
        classification = classify_request(request.subject, request.body, request.sender_email)
        request.category = classification.category
        request.priority = classification.priority
        request.sentiment = classification.sentiment
        request.language = classification.language
        request.confidence = classification.confidence
        request.urgency_score = classification.urgency_score
        request.entities = classification.entities

        sequence = 1
        _add_step(
            db,
            run,
            sequence,
            "classify",
            "تصنيف الطلب واستخراج البيانات",
            {"subject": request.subject, "channel": request.channel},
            {
                "category": classification.category,
                "priority": classification.priority,
                "sentiment": classification.sentiment,
                "language": classification.language,
                "confidence": classification.confidence,
                "urgency_score": classification.urgency_score,
                "decision_summary": (
                    f"Classified as {classification.category} from matched terms: "
                    f"{classification.matched_terms or ['no strong keyword match']}."
                ),
                "matched_terms": classification.matched_terms,
                "entities": classification.entities,
            },
        )

        sequence += 1
        search_result = execute_tool(
            db,
            workspace_id=run.workspace_id,
            request=request,
            tool_name="search_documents",
            payload={
                "query": f"{request.subject}\n{request.body}",
                "limit": 4,
                "preferred_sources": list(CATEGORY_PREFERRED_SOURCES.get(classification.category, ())),
            },
        )
        citations = search_result["hits"]
        _add_step(
            db,
            run,
            sequence,
            "tool",
            "البحث في مستندات الشركة",
            {"tool": "search_documents", "query": request.subject},
            {
                "citations": citations,
                "decision_summary": (
                    f"Hybrid retrieval returned {len(citations)} cited chunk(s); "
                    "scores combine vector similarity and lexical BM25-style matching."
                ),
            },
        )

        rules = db.scalars(select(AutomationRule).where(AutomationRule.workspace_id == run.workspace_id)).all()
        draft_provider = DraftProvider()
        run.provider = draft_provider.name
        plan = build_plan(request, classification, citations, rules, draft_provider)
        request.priority = plan.priority

        sequence += 1
        _add_step(
            db,
            run,
            sequence,
            "plan",
            "إنشاء خطة التنفيذ",
            {"category": classification.category, "matched_rule_ids": plan.matched_rule_ids},
            {
                "provider": plan.source,
                "decision_summary": plan.decision_summary,
                "actions": [
                    {
                        "tool": action.tool_name,
                        "title": action.title,
                        "requires_approval": action.requires_approval,
                        "reason": action.reason,
                    }
                    for action in plan.actions
                ],
            },
        )

        pending_approvals = 0
        for action in plan.actions:
            sequence += 1
            policy_requires_approval = TOOL_REGISTRY[action.tool_name].policy == "approval"
            if action.requires_approval or policy_requires_approval:
                approval = Approval(
                    workspace_id=run.workspace_id,
                    run_id=run.id,
                    tool_name=action.tool_name,
                    title=action.title,
                    payload=action.payload,
                )
                db.add(approval)
                db.flush()
                pending_approvals += 1
                _add_step(
                    db,
                    run,
                    sequence,
                    "approval",
                    action.title,
                    {"tool": action.tool_name, "payload": action.payload},
                    {"approval_id": approval.id, "status": "pending"},
                    status="waiting_approval",
                )
                record_audit(
                    db,
                    run.workspace_id,
                    "agent",
                    run.id,
                    "approval.requested",
                    "approval",
                    approval.id,
                    {"tool": action.tool_name, "request_id": request.id},
                )
            else:
                result = execute_tool(
                    db,
                    workspace_id=run.workspace_id,
                    request=request,
                    tool_name=action.tool_name,
                    payload=action.payload,
                )
                _add_step(
                    db,
                    run,
                    sequence,
                    "tool",
                    action.title,
                    {"tool": action.tool_name, "payload": action.payload},
                    result,
                )
                record_audit(
                    db,
                    run.workspace_id,
                    "agent",
                    run.id,
                    "tool.executed",
                    "agent_run",
                    run.id,
                    {"tool": action.tool_name, "result": result},
                )

        run.status = "waiting_approval" if pending_approvals else "completed"
        request.status = "waiting_approval" if pending_approvals else "processed"
        run.summary = (
            f"تم تصنيف الطلب كـ {classification.category} بأولوية {plan.priority}، "
            f"وتنفيذ {len(plan.actions) - pending_approvals} إجراء داخلي، "
            f"وإرسال {pending_approvals} إجراء للمراجعة."
        )
        run.finished_at = datetime.now(UTC)
        record_audit(
            db,
            run.workspace_id,
            "agent",
            run.id,
            "run.processed",
            "agent_run",
            run.id,
            {"status": run.status, "category": classification.category, "citations": len(citations)},
        )
        db.commit()
        db.refresh(run)
        return run
    except Exception as exc:  # Worker retries transient failures; final state stays visible.
        db.rollback()
        run = db.get(AgentRun, run.id)
        if run is None:
            raise
        run.error = str(exc)
        run.attempts += 1  # the increment above was rolled back with the failure
        run.status = "queued" if run.attempts < MAX_ATTEMPTS else "failed"
        run.finished_at = datetime.now(UTC)
        db.commit()
        return run


def decide_approval(db: Session, approval: Approval, *, approved: bool, user_id: str) -> Approval:
    if approval.status != "pending":
        return approval

    run = db.get(AgentRun, approval.run_id)
    request = db.get(IncomingRequest, run.request_id) if run else None
    approval.decided_by = user_id

    if approved and run is not None and request is not None:
        approval.result = execute_tool(
            db,
            workspace_id=approval.workspace_id,
            request=request,
            tool_name=approval.tool_name,
            payload=approval.payload,
        )
        approval.status = "approved"
    else:
        approval.status = "rejected"
        approval.result = {"reason": "Rejected by reviewer"}

    record_audit(
        db,
        approval.workspace_id,
        "user",
        user_id,
        f"approval.{approval.status}",
        "approval",
        approval.id,
        {"tool": approval.tool_name, "result": approval.result},
    )

    db.flush()
    if run is not None:
        pending = db.scalar(select(Approval).where(Approval.run_id == run.id, Approval.status == "pending"))
        if pending is None:
            run.status = "completed"
            if request is not None:
                request.status = "processed"
    db.commit()
    db.refresh(approval)
    return approval


def rules_for_request(db: Session, workspace_id: str, request: IncomingRequest) -> list[AutomationRule]:
    classification = classify_request(request.subject, request.body, request.sender_email)
    rules = db.scalars(select(AutomationRule).where(AutomationRule.workspace_id == workspace_id)).all()
    return matching_rules(request, classification, rules)
