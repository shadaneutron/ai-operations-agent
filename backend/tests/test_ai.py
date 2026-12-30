import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.agent.llm import parse_llm_plan
from app.db import Base
from app.models import Workspace
from app.services.classifier import classify_request
from app.services.documents import chunk_text, ingest_document, search_documents
from app.services.text import normalize_text, tokenize


def test_arabic_normalization():
    assert normalize_text("الإستردادُ في الفاتورةِ") == "الاسترداد في الفاتوره"
    assert "استرداد" in tokenize("أريد الإسترداد الآن")


def test_classifier_extracts_entities_and_urgency():
    result = classify_request(
        "مشكلة دخول عاجلة",
        "لا يعمل تسجيل الدخول اليوم، تواصل معي على omar@example.com ورقم الطلب ORD-42",
    )
    assert result.category == "technical_support"
    assert result.priority == "urgent"
    assert result.urgency_score >= 0.75
    assert result.entities["email"] == "omar@example.com"
    assert result.entities["reference"] == "ORD-42"
    assert "due_at" in result.entities


def test_chunking_keeps_heading_and_offsets():
    content = "# Refunds\n\n" + ("Refund policy sentence. " * 60) + "\n\n# Support\n\nLogin help."
    chunks = chunk_text(content, max_chars=240, overlap=40)
    assert len(chunks) > 2
    assert chunks[0].heading == "Refunds"
    assert all(chunk.char_end > chunk.char_start for chunk in chunks)


def test_hybrid_retrieval_ranks_relevant_arabic_document():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine)()
    workspace = Workspace(name="Test", slug="test")
    db.add(workspace)
    db.flush()
    ingest_document(
        db,
        workspace.id,
        "سياسة الاسترداد",
        "policy",
        "يمكن استرداد قيمة الاشتراك خلال 14 يومًا بعد موافقة مسؤول العمليات.",
    )
    ingest_document(
        db,
        workspace.id,
        "دليل الاجتماعات",
        "meetings",
        "تُجدول اجتماعات العملاء من الأحد إلى الخميس ويُرسل تأكيد الموعد قبلها بيوم.",
    )
    db.commit()

    hits = search_documents(db, workspace.id, "كيف أطلب refund للفاتورة؟")
    assert hits
    assert hits[0]["document_title"] == "سياسة الاسترداد"
    assert hits[0]["score"] >= hits[-1]["score"]
    assert hits[0]["chunk_id"]


def test_invalid_llm_plan_is_rejected():
    with pytest.raises(ValueError):
        parse_llm_plan('{"summary":"x","actions":[{"tool_name":"send_email","title":"Send","payload":{}}]}')
    with pytest.raises(ValueError):
        parse_llm_plan(
            {
                "summary": "x",
                "actions": [{"tool_name": "create_task", "title": "Task", "payload": {"title": ""}}],
            }
        )


def test_valid_llm_plan_is_schema_normalized():
    plan = parse_llm_plan(
        {
            "summary": "Create a task",
            "actions": [
                {
                    "tool_name": "create_task",
                    "title": "Follow up",
                    "payload": {"title": "Call customer", "priority": "high"},
                    "reason": "Customer asked for a call",
                }
            ],
        }
    )
    assert plan.actions[0].payload["description"] == ""
