"""Seed the demo workspace with the real public-source knowledge base.

The knowledge base is ingested from public Vodafone Egypt pages
(backend/data/vodafone_sources.json, refresh with
`python -m app.ingest_vodafone`). This is an unofficial portfolio demo:
not affiliated with Vodafone, no live Vodafone systems are touched.

Usage: python -m app.seed
Demo login: demo@wasl.local / demo12345
"""

from sqlalchemy import select

from app.agent.executor import process_run
from app.db import SessionLocal, init_db
from app.models import AgentRun, IncomingRequest, Membership, User, Workspace
from app.security import hash_password
from app.services.classifier import classify_request
from app.services.provisioning import provision_workspace

DEMO_EMAIL = "demo@wasl.local"
DEMO_PASSWORD = "demo12345"
WORKSPACE_NAME = "Telecom Support Ops — Vodafone Egypt KB (Unofficial Demo)"
WORKSPACE_SLUG = "telecom-support-ops-demo"

# Sample incoming requests so the inbox is not empty on first login.
# They are labelled samples; everything the agent answers comes from the
# real ingested documents.
SAMPLE_REQUESTS = [
    {
        "channel": "email",
        "sender_name": "منى حسن (sample)",
        "sender_email": "mona@example.com",
        "subject": "استرجاع موبايل اشتريته من المتجر الإلكتروني",
        "body": (
            "اشتريت موبايل من الأونلاين شوب ووصلني من يومين، وعايزة أعمل استرجاع للمنتج "
            "واسترداد المبلغ. رقم الطلب VF-1042. إيه الشروط والمدة؟"
        ),
    },
    {
        "channel": "message",
        "sender_name": "Omar Adel (sample)",
        "sender_email": "omar@example.com",
        "subject": "Home DSL speed drops every evening",
        "body": (
            "My ADSL home internet becomes very slow at night and the router disconnects. "
            "Is this the fair usage policy? This is urgent, I work from home."
        ),
    },
    {
        "channel": "form",
        "sender_name": "سارة محمود (sample)",
        "sender_email": "sara@example.com",
        "subject": "تحويل فودافون كاش موصلش",
        "body": "حولت فلوس من فودافون كاش من ساعتين والحوالة لسه موصلتش للمستلم، وعايزة أعرف رسوم التحويل.",
    },
]


def seed() -> None:
    init_db()
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == DEMO_EMAIL))
        if user is None:
            user = User(
                email=DEMO_EMAIL,
                full_name="Shada Khaled (demo)",
                password_hash=hash_password(DEMO_PASSWORD),
            )
            workspace = Workspace(name=WORKSPACE_NAME, slug=WORKSPACE_SLUG)
            db.add_all([user, workspace])
            db.flush()
            db.add(Membership(user_id=user.id, workspace_id=workspace.id, role="owner"))
            db.commit()
        else:
            workspace = db.scalar(
                select(Workspace)
                .join(Membership, Membership.workspace_id == Workspace.id)
                .where(Membership.user_id == user.id)
                .order_by(Workspace.created_at)
            )
        assert workspace is not None

        ingested = provision_workspace(db, workspace.id)
        db.commit()

        if not db.scalar(select(IncomingRequest).where(IncomingRequest.workspace_id == workspace.id)):
            created = []
            for payload in SAMPLE_REQUESTS:
                classification = classify_request(payload["subject"], payload["body"], payload["sender_email"])
                item = IncomingRequest(
                    workspace_id=workspace.id,
                    **payload,
                    category=classification.category,
                    priority=classification.priority,
                    sentiment=classification.sentiment,
                    language=classification.language,
                    confidence=classification.confidence,
                    urgency_score=classification.urgency_score,
                    entities=classification.entities,
                )
                db.add(item)
                created.append(item)
            db.flush()
            runs = [AgentRun(workspace_id=workspace.id, request_id=item.id) for item in created]
            db.add_all(runs)
            db.commit()
            for run in runs[:2]:
                process_run(db, run)

        print(f"Demo workspace ready: {workspace.name} ({workspace.id})")
        print(f"Knowledge base documents ingested this run: {ingested}")
        print(f"Login: {DEMO_EMAIL} / {DEMO_PASSWORD}")


if __name__ == "__main__":
    seed()
