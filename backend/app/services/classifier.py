from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from app.services.text import detect_language, normalize_text

CATEGORY_KEYWORDS: dict[str, tuple[str, ...]] = {
    "eshop_orders": (
        "المتجر الالكتروني",
        "المتجر الإلكتروني",
        "اونلاين شوب",
        "online shop",
        "e-shop",
        "eshop",
        "استرجاع المنتج",
        "استبدال المنتج",
        "ارجاع المنتج",
        "إرجاع المنتج",
        "return the product",
        "exchange the product",
        "طلب الشراء",
        "رقم الطلب",
        "order number",
        "توصيل الطلب",
        "شحن الطلب",
        "delivery of my order",
        "منتج وصل",
        "المنتج تالف",
        "damaged product",
    ),
    "vodafone_cash": (
        "فودافون كاش",
        "vodafone cash",
        "vf cash",
        "المحفظة",
        "تحويل فلوس",
        "حوالة",
        "سحب من المحفظة",
        "ايداع",
        "إيداع",
        "wallet transfer",
        "cash withdrawal",
    ),
    "home_internet": (
        "adsl",
        "الانترنت المنزلي",
        "الإنترنت المنزلي",
        "home internet",
        "راوتر",
        "router",
        "سرعة النت",
        "النت بطيء",
        "النت بيقطع",
        "خط ارضي",
        "خط أرضي",
        "landline",
        "fair usage",
        "الاستخدام العادل",
    ),
    "mobile_bundles": (
        "فليكس",
        "flex bundle",
        "باقة النت",
        "باقة المكالمات",
        "تجديد الباقة",
        "رصيدي خلص",
        "شحن رصيد",
        "recharge",
        "bundle renewal",
        "وحدات فليكس",
        "flex units",
    ),
    "network": (
        "الشبكة ضعيفة",
        "مفيش شبكة",
        "no signal",
        "weak signal",
        "التغطية",
        "coverage",
        "المكالمات بتقطع",
        "call drops",
        "roaming",
        "تجوال",
    ),
    "account_services": (
        "نقل الخط",
        "استبدال شريحة",
        "شريحة تالفة",
        "sim replacement",
        "تغيير الرقم",
        "الغاء الخط",
        "إلغاء الخط",
        "cancel my line",
        "فرع فودافون",
        "مركز خدمة",
        "service center",
        "صيانة الجهاز",
        "device repair",
        "ضمان الجهاز",
        "warranty",
    ),
    "billing": (
        "فاتورة",
        "فواتير",
        "دفع",
        "مدفوعات",
        "استرداد",
        "خصم",
        "اشتراك",
        "سعر",
        "تسعير",
        "invoice",
        "billing",
        "payment",
        "refund",
        "charge",
        "subscription",
        "pricing",
        "quote",
    ),
    "technical_support": (
        "خطأ",
        "مشكلة تقنية",
        "لا يعمل",
        "مش شغال",
        "تسجيل الدخول",
        "كلمة المرور",
        "عطل",
        "توقف",
        "error",
        "bug",
        "login",
        "password",
        "broken",
        "not working",
        "crash",
        "technical",
    ),
    "complaint": (
        "شكوى",
        "غير راض",
        "سيئ",
        "تأخير",
        "لم يصل",
        "زعلان",
        "غاضب",
        "استياء",
        "complaint",
        "unhappy",
        "terrible",
        "delayed",
        "angry",
        "disappointed",
    ),
    "scheduling": (
        "اجتماع",
        "موعد",
        "جدولة",
        "مكالمة",
        "غدا",
        "غدًا",
        "الأسبوع القادم",
        "تأجيل",
        "meeting",
        "schedule",
        "appointment",
        "call",
        "tomorrow",
        "reschedule",
        "calendar",
    ),
    "sales": (
        "عرض سعر",
        "شراء",
        "منتج",
        "خدمة",
        "تجربة",
        "demo",
        "باقة",
        "طلب جديد",
        "buy",
        "purchase",
        "product",
        "service",
        "trial",
        "package",
        "new order",
        "sales",
    ),
}

URGENT_WORDS = ("عاجل", "فورا", "فورًا", "الآن", "اليوم", "urgent", "asap", "immediately", "today")
NEGATIVE_WORDS = ("شكوى", "سيئ", "غاضب", "زعلان", "تأخير", "لم يصل", "angry", "terrible", "unhappy", "broken")
POSITIVE_WORDS = ("شكرا", "شكرًا", "ممتاز", "رائع", "سعيد", "thanks", "thank you", "great", "excellent")

EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
PHONE_RE = re.compile(r"(?:\+?\d[\d\s-]{7,}\d)")
ISO_DATE_RE = re.compile(r"\b(20\d{2}-\d{2}-\d{2})\b")
ORDER_RE = re.compile(
    r"(?:طلب|order|invoice|فاتورة|مرجع|reference)\s*(?:رقم|no\.?|id|#)?\s*[:#]?\s*([A-Z0-9][A-Z0-9-]{2,})",
    re.IGNORECASE,
)


@dataclass
class Classification:
    category: str
    priority: str
    sentiment: str
    language: str
    confidence: float
    urgency_score: float
    matched_terms: list[str]
    entities: dict


def _contains(text: str, term: str) -> bool:
    return normalize_text(term) in text


def classify_request(subject: str, body: str, sender_email: str = "") -> Classification:
    text = normalize_text(f"{subject}\n{body}")
    scores: dict[str, list[str]] = {}
    for category, keywords in CATEGORY_KEYWORDS.items():
        matched = [word for word in keywords if _contains(text, word)]
        if matched:
            scores[category] = matched

    if scores:
        category, matched = max(scores.items(), key=lambda item: (len(item[1]), item[0]))
        confidence = min(0.95, 0.55 + 0.12 * len(matched))
    else:
        category, matched, confidence = "general", [], 0.4

    urgent_hits = sum(1 for word in URGENT_WORDS if _contains(text, word))
    urgency_score = min(1.0, 0.25 + 0.25 * urgent_hits)
    if category == "complaint":
        urgency_score = min(1.0, urgency_score + 0.2)
    if category == "technical_support" and any(word in text for word in ("توقف", "blocked", "down")):
        urgency_score = min(1.0, urgency_score + 0.25)
    priority = "urgent" if urgency_score >= 0.75 else "high" if urgency_score >= 0.5 else "normal"

    if any(_contains(text, word) for word in NEGATIVE_WORDS):
        sentiment = "negative"
    elif any(_contains(text, word) for word in POSITIVE_WORDS):
        sentiment = "positive"
    else:
        sentiment = "neutral"

    language = detect_language(f"{subject}\n{body}")
    entities = extract_entities(subject, body, sender_email)
    return Classification(
        category, priority, sentiment, language, round(confidence, 2), round(urgency_score, 2), matched, entities
    )


def extract_entities(subject: str, body: str, sender_email: str = "") -> dict:
    text = f"{subject}\n{body}"
    lowered = normalize_text(text)
    entities: dict[str, object] = {}

    email = EMAIL_RE.search(text)
    if email or sender_email:
        entities["email"] = email.group(0) if email else sender_email
    phone = PHONE_RE.search(text)
    if phone:
        entities["phone"] = re.sub(r"\s+", " ", phone.group(0)).strip()
    order = ORDER_RE.search(text)
    if order:
        entities["reference"] = order.group(1)

    due_at = _extract_due_at(lowered)
    if due_at:
        entities["due_at"] = due_at.isoformat()
    return entities


def _extract_due_at(text: str) -> datetime | None:
    iso = ISO_DATE_RE.search(text)
    if iso:
        try:
            return datetime.fromisoformat(iso.group(1)).replace(hour=10, tzinfo=UTC)
        except ValueError:
            return None
    now = datetime.now(UTC)
    if "غدا" in text or "غدًا" in text or "tomorrow" in text:
        return (now + timedelta(days=1)).replace(hour=10, minute=0, second=0, microsecond=0)
    if "اليوم" in text or "today" in text:
        return now.replace(hour=17, minute=0, second=0, microsecond=0)
    if "الأسبوع القادم" in text or "next week" in text:
        return (now + timedelta(days=7)).replace(hour=10, minute=0, second=0, microsecond=0)
    return None
