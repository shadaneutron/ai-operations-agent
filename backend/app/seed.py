"""Seed a fictional demo company workspace. No real company data is used.

Usage: python -m app.seed
Demo login: demo@wasl.local / demo12345
"""

from sqlalchemy import select

from app.agent.executor import process_run
from app.db import SessionLocal, init_db
from app.models import AgentRun, AutomationRule, IncomingRequest, Membership, User, Workspace
from app.security import hash_password
from app.services.classifier import classify_request
from app.services.documents import ingest_document

DEMO_EMAIL = "demo@wasl.local"
DEMO_PASSWORD = "demo12345"

DOCUMENTS = [
    (
        "كتالوج خدمات Noor Digital Studio وسياسة التسعير",
        "fictional-demo/service-catalog",
        """# كتالوج الخدمات
Noor Digital Studio شركة خيالية أُنشئت خصيصًا لهذا المشروع التجريبي، وجميع الأسعار والسياسات هنا أمثلة للعرض فقط.
تقدم الشركة خدمات تصميم مواقع، أتمتة عمليات، ودعم تقني للشركات الصغيرة.
تبدأ باقة الموقع التعريفي من 15000 جنيه، وتبدأ مشاريع الأتمتة من 25000 جنيه بعد جلسة اكتشاف.
أي عرض سعر نهائي يحتاج مراجعة بشرية ولا يُرسل للعميل تلقائيًا.""",
    ),
    (
        "سياسة الاسترداد والإلغاء",
        "fictional-demo/refund-policy",
        """# الاسترداد والإلغاء
يمكن للعميل طلب إلغاء الاشتراك خلال 14 يومًا من تاريخ الدفع إذا لم يبدأ تنفيذ الخدمة.
تُراجع طلبات الاسترداد يدويًا، ويحتاج أي استرداد إلى موافقة مسؤول العمليات قبل التنفيذ.
إذا بدأ العمل، يُحسب الجزء المنفذ ويُسترد المبلغ المتبقي فقط بعد المراجعة.""",
    ),
    (
        "اتفاقية مستوى الدعم الفني SLA",
        "fictional-demo/support-sla",
        """# Support SLA
Critical incidents that block login or stop the whole team are acknowledged within two business hours.
Normal support requests are answered within one business day.
عند وجود مشكلة في تسجيل الدخول، يتحقق الدعم من البريد وحالة الحساب قبل التصعيد للفريق التقني.""",
    ),
    (
        "قواعد حجز الاجتماعات",
        "fictional-demo/meeting-rules",
        """# حجز الاجتماعات
تُجدول اجتماعات العملاء من الأحد إلى الخميس بين 10 صباحًا و4 عصرًا بتوقيت القاهرة.
يُرسل تأكيد الموعد قبل الاجتماع بيوم واحد، ويمكن تأجيل الاجتماع مرة واحدة دون رسوم.
Meeting notes are saved to the customer record after the call.""",
    ),
    (
        "شروط الفواتير والدفع",
        "fictional-demo/invoice-terms",
        """# الفواتير والدفع
تُصدر الفاتورة بعد تأكيد نطاق العمل، ويستحق الدفع خلال 7 أيام ما لم يُتفق على غير ذلك.
Invoice copies can be resent from the customer record.
لا تُغيّر بيانات الدفع أو تُرسل روابط دفع جديدة إلا بعد تحقق بشري من هوية العميل.""",
    ),
    (
        "سياسة التصعيد والشكاوى",
        "fictional-demo/escalation-policy",
        """# التصعيد
تُصعّد الشكاوى المتكررة أو التأخير الذي يؤثر على عمل العميل إلى مسؤول العمليات في نفس يوم العمل.
A complaint about a delayed delivery receives a high-priority follow-up task.
لا يعد فريق الدعم بتعويض أو خصم قبل موافقة الإدارة.""",
    ),
    (
        "الأسئلة الشائعة FAQ",
        "fictional-demo/faq",
        """# FAQ
هل يمكن تجربة الخدمة؟ يمكن حجز جلسة تعريفية قصيرة قبل اختيار الباقة.
How long does onboarding take? Most small teams finish onboarding within three business days.
كيف أتابع طلبي؟ يرسل الفريق تحديثًا عند تغيير حالة الطلب أو اكتمال خطوة مهمة.""",
    ),
]

REQUESTS = [
    {
        "channel": "email",
        "sender_name": "منى حسن",
        "sender_email": "mona@example.com",
        "subject": "طلب استرداد قيمة الاشتراك",
        "body": "مرحبًا، دفعت اشتراك الشهر الماضي ولم أستخدم الخدمة. هل يمكن استرداد المبلغ؟ رقم الفاتورة INV-1042.",
    },
    {
        "channel": "message",
        "sender_name": "Omar Adel",
        "sender_email": "omar@example.com",
        "subject": "Login error for the whole team",
        "body": "Hi, our team cannot login since this morning and work is blocked. This is urgent, please help today.",
    },
    {
        "channel": "form",
        "sender_name": "سارة محمود",
        "sender_email": "sara@example.com",
        "subject": "حجز اجتماع تعريفي غدًا",
        "body": "أرغب في حجز اجتماع غدًا للتعرف على الباقة المناسبة لفريقنا، ونريد عرض سعر بعد الاجتماع.",
    },
]


def seed() -> None:
    init_db()
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == DEMO_EMAIL))
        if user is None:
            user = User(email=DEMO_EMAIL, full_name="Shada Khaled", password_hash=hash_password(DEMO_PASSWORD))
            workspace = Workspace(name="Noor Digital Studio (Fictional Demo)", slug="noor-digital-studio-demo")
            db.add_all([user, workspace])
            db.flush()
            db.add(Membership(user_id=user.id, workspace_id=workspace.id, role="owner"))
            db.commit()
        else:
            workspace = db.scalar(
                select(Workspace)
                .join(Membership, Membership.workspace_id == Workspace.id)
                .where(Membership.user_id == user.id)
            )
        assert workspace is not None

        if not db.scalar(select(IncomingRequest).where(IncomingRequest.workspace_id == workspace.id)):
            for title, source, content in DOCUMENTS:
                ingest_document(db, workspace.id, title, source, content)
            db.add_all(
                [
                    AutomationRule(
                        workspace_id=workspace.id,
                        name="طلبات الاسترداد تحتاج موافقة",
                        trigger_category="billing",
                        trigger_keyword="استرداد",
                        action_type="require_approval",
                    ),
                    AutomationRule(
                        workspace_id=workspace.id,
                        name="الشكاوى أولوية عالية",
                        trigger_category="complaint",
                        action_type="set_priority",
                        action_value="high",
                    ),
                ]
            )
            created_requests = []
            for payload in REQUESTS:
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
                created_requests.append(item)
            db.flush()
            runs = [AgentRun(workspace_id=workspace.id, request_id=item.id) for item in created_requests]
            db.add_all(runs)
            db.commit()
            for run in runs[:2]:
                process_run(db, run)
        print(f"Demo workspace ready: {workspace.name} ({workspace.id})")
        print(f"Login: {DEMO_EMAIL} / {DEMO_PASSWORD}")


if __name__ == "__main__":
    seed()
