"""Provision a fresh workspace with the public-source knowledge base.

The Vodafone Egypt snapshot (backend/data/vodafone_sources.json) is ingested
into every new workspace so a registered user can run the agent immediately.
Documents are real public pages; the workspace itself is the user's own.
"""

from __future__ import annotations

import os
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import AutomationRule, Document
from app.services.documents import ingest_document

DEFAULT_RULES = [
    {
        "name": "طلبات الاسترجاع والاسترداد تحتاج موافقة",
        "trigger_category": "eshop_orders",
        "trigger_keyword": "",
        "action_type": "require_approval",
        "action_value": "",
    },
    {
        "name": "الشكاوى أولوية عالية",
        "trigger_category": "complaint",
        "trigger_keyword": "",
        "action_type": "set_priority",
        "action_value": "high",
    },
    {
        "name": "مشاكل فودافون كاش أولوية عالية",
        "trigger_category": "vodafone_cash",
        "trigger_keyword": "",
        "action_type": "set_priority",
        "action_value": "high",
    },
]


def _parse_fetched_at(value: object) -> datetime | None:
    if isinstance(value, datetime):
        return value
    if isinstance(value, str) and value:
        try:
            return datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            return None
    return None


def load_knowledge_snapshot() -> list[dict]:
    """Return ingested public-source documents, or [] if not yet ingested."""
    if os.environ.get("WASL_KB_SNAPSHOT", "").lower() == "off":
        return []
    try:
        from app.ingest_vodafone import load_snapshot
    except ImportError:
        return []
    try:
        return load_snapshot()
    except (OSError, ValueError):
        return []


def provision_workspace(db: Session, workspace_id: str) -> int:
    """Ingest the knowledge base + default rules into a workspace.

    Idempotent: documents already present (matched by source_url) and
    existing rules are left untouched. Returns documents ingested.
    """
    existing_urls = set(
        db.scalars(select(Document.source_url).where(Document.workspace_id == workspace_id)).all()
    )
    ingested = 0
    for item in load_knowledge_snapshot():
        source_url = str(item.get("source_url", ""))
        content = str(item.get("content", "")).strip()
        if not content or (source_url and source_url in existing_urls):
            continue
        ingest_document(
            db,
            workspace_id,
            str(item.get("title", "Untitled source")),
            str(item.get("slug") or item.get("source") or "vodafone-egypt-public"),
            content,
            source_url=source_url,
            fetched_at=_parse_fetched_at(item.get("fetched_at")),
            content_hash=str(item.get("content_hash", "")),
            language=str(item.get("language", "")),
        )
        ingested += 1

    has_rules = db.scalar(select(AutomationRule).where(AutomationRule.workspace_id == workspace_id))
    if has_rules is None:
        db.add_all([AutomationRule(workspace_id=workspace_id, **rule) for rule in DEFAULT_RULES])
    db.flush()
    return ingested
