from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

from app.agent.llm import DraftProvider
from app.agent.tools import TOOL_REGISTRY
from app.models import AutomationRule, IncomingRequest
from app.services.classifier import Classification

CATEGORY_TASK_TITLES = {
    "eshop_orders": "متابعة طلب المتجر الإلكتروني",
    "vodafone_cash": "مراجعة عملية فودافون كاش",
    "home_internet": "فحص مشكلة الإنترنت المنزلي",
    "mobile_bundles": "مراجعة الباقة والرصيد",
    "network": "فحص مشكلة الشبكة والتغطية",
    "account_services": "متابعة خدمة الحساب أو الفرع",
    "billing": "مراجعة طلب الفوترة",
    "technical_support": "فحص مشكلة الدعم الفني",
    "complaint": "متابعة شكوى العميل",
    "scheduling": "تأكيد الموعد المطلوب",
    "sales": "متابعة فرصة البيع",
    "general": "مراجعة الطلب الوارد",
}


@dataclass
class PlannedAction:
    tool_name: str
    title: str
    payload: dict
    requires_approval: bool = False
    reason: str = ""


@dataclass
class Plan:
    actions: list[PlannedAction] = field(default_factory=list)
    matched_rule_ids: list[str] = field(default_factory=list)
    priority: str = "normal"
    source: str = "deterministic-local"
    decision_summary: str = ""


def matching_rules(
    request: IncomingRequest, classification: Classification, rules: list[AutomationRule]
) -> list[AutomationRule]:
    text = f"{request.subject}\n{request.body}".lower()
    matched = []
    for rule in rules:
        if not rule.enabled:
            continue
        category_ok = not rule.trigger_category or rule.trigger_category == classification.category
        keyword_ok = not rule.trigger_keyword or rule.trigger_keyword.lower() in text
        if category_ok and keyword_ok and (rule.trigger_category or rule.trigger_keyword):
            matched.append(rule)
    return matched


def build_plan(
    request: IncomingRequest,
    classification: Classification,
    citations: list[dict],
    rules: list[AutomationRule],
    draft_provider: DraftProvider,
) -> Plan:
    matched = matching_rules(request, classification, rules)
    priority = classification.priority
    force_approval = False
    extra_actions: set[str] = set()

    for rule in matched:
        if rule.action_type == "set_priority" and rule.action_value:
            priority = rule.action_value
        elif rule.action_type == "require_approval":
            force_approval = True
        elif rule.action_type in {"create_task", "draft_reply"}:
            extra_actions.add(rule.action_type)

    due_at = classification.entities.get("due_at")
    actions = [
        PlannedAction(
            tool_name="create_task",
            title=CATEGORY_TASK_TITLES[classification.category],
            payload={
                "title": f"{CATEGORY_TASK_TITLES[classification.category]}: {request.subject}",
                "description": request.body[:800],
                "priority": priority,
                "due_at": due_at,
            },
            requires_approval=force_approval,
            reason="Internal work item created from the classified request.",
        )
    ]

    customer_key = request.sender_email or str(classification.entities.get("email", ""))
    if customer_key:
        actions.append(
            PlannedAction(
                tool_name="add_customer_note",
                title="إضافة ملاحظة للعميل",
                payload={
                    "customer_key": customer_key,
                    "note": f"{classification.category}: {request.subject}",
                },
                reason="Keep the customer timeline in sync with the inbox.",
            )
        )

    if due_at or priority in {"high", "urgent"}:
        scheduled = due_at or (datetime.now(UTC) + timedelta(days=1)).isoformat()
        actions.append(
            PlannedAction(
                tool_name="schedule_follow_up",
                title="جدولة متابعة",
                payload={"title": f"متابعة: {request.subject}", "scheduled_for": scheduled},
                reason="The request has a deadline or elevated priority.",
            )
        )

    # A reply is always external-facing, so policy keeps it behind approval.
    draft = draft_provider.draft_reply(
        language=classification.language,
        subject=request.subject,
        body=request.body,
        citations=citations,
    )
    actions.append(
        PlannedAction(
            tool_name="draft_reply",
            title="مراجعة مسودة الرد",
            payload={
                "channel": request.channel,
                "subject": f"Re: {request.subject}",
                "body": draft,
                "recipient": customer_key,
            },
            requires_approval=True,
            reason="External messages require human approval.",
        )
    )

    source = "deterministic-local"
    decision_summary = "Deterministic planner selected internal actions and held the external reply for approval."
    llm_plan = draft_provider.structured_plan(
        subject=request.subject,
        body=request.body,
        category=classification.category,
        priority=priority,
        citations=citations,
    )
    if llm_plan is not None:
        proposed = []
        for item in llm_plan.actions:
            definition = TOOL_REGISTRY[item.tool_name]
            proposed.append(
                PlannedAction(
                    tool_name=item.tool_name,
                    title=item.title,
                    payload=item.payload,
                    requires_approval=force_approval or definition.policy == "approval",
                    reason=item.reason or "Validated LLM-proposed action.",
                )
            )
        # Safety invariants stay local even when the LLM plans: an internal
        # task and an approval-gated reply must always exist.
        proposed_tools = {action.tool_name for action in proposed}
        for fallback in actions:
            if fallback.tool_name in {"create_task", "draft_reply"} and fallback.tool_name not in proposed_tools:
                proposed.append(fallback)
        actions = proposed
        source = draft_provider.name
        decision_summary = llm_plan.summary or "Validated structured LLM plan."

    return Plan(
        actions=actions,
        matched_rule_ids=[rule.id for rule in matched],
        priority=priority,
        source=source,
        decision_summary=decision_summary,
    )
