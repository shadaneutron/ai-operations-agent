"""Import and clean the external multilingual support-ticket dataset.

Source: Tobias Bueck, "Multilingual Customer Support Tickets" on Kaggle,
licensed CC BY 4.0. See docs/data-card.md for attribution and limitations.
Only subject/body and routing labels are retained; personal fields are dropped.
"""

from __future__ import annotations

import re
from pathlib import Path

import pandas as pd

PERSONAL_COLUMNS = {
    "name",
    "email",
    "age",
    "gender",
    "customer_name",
    "customer_email",
    "sender",
    "sender_email",
    "phone",
    "address",
}

QUEUE_TO_CATEGORY = {
    "billing and payments": "billing",
    "billing": "billing",
    "payments": "billing",
    "technical support": "technical_support",
    "it support": "technical_support",
    "product support": "technical_support",
    "customer service": "general",
    "general inquiry": "general",
    "sales and pre-sales": "sales",
    "sales": "sales",
    "returns and exchanges": "complaint",
    "complaints": "complaint",
    "service outages and maintenance": "technical_support",
    "human resources": "general",
}

TYPE_TO_CATEGORY = {
    "incident": "technical_support",
    "problem": "technical_support",
    "question": "general",
    "request": "general",
    "complaint": "complaint",
    "refund": "billing",
    "billing": "billing",
    "sales": "sales",
}

KEYWORD_CATEGORY = [
    ("billing", ("invoice", "refund", "payment", "billing", "charge", "rechnung", "erstattung")),
    ("complaint", ("complaint", "unhappy", "delayed", "beschwerde", "verspätet")),
    ("sales", ("buy", "purchase", "quote", "pricing", "kaufen", "angebot")),
    ("scheduling", ("meeting", "appointment", "schedule", "termin", "besprechung")),
    ("technical_support", ("error", "login", "password", "broken", "fehler", "passwort")),
]


def map_category(row: pd.Series) -> str:
    queue = str(row.get("queue", "")).strip().lower()
    if queue in QUEUE_TO_CATEGORY:
        return QUEUE_TO_CATEGORY[queue]
    ticket_type = str(row.get("type", "")).strip().lower()
    tags = str(row.get("tag_1", "")).lower()
    text = f"{row.get('subject', '')} {row.get('body', '')} {tags}".lower()
    for category, keywords in KEYWORD_CATEGORY:
        if any(keyword in text for keyword in keywords):
            return category
    return TYPE_TO_CATEGORY.get(ticket_type, "general")


def clean_text(value: object) -> str:
    text = "" if pd.isna(value) else str(value)
    text = re.sub(r"[\w.+-]+@[\w-]+\.[\w.-]+", "[email]", text)
    text = re.sub(r"https?://\S+", "[url]", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text[:4000]


def load_tickets(csv_path: str | Path) -> pd.DataFrame:
    frame = pd.read_csv(csv_path, low_memory=False)
    frame.columns = [str(column).strip().lower() for column in frame.columns]
    frame = frame.drop(columns=[c for c in frame.columns if c in PERSONAL_COLUMNS], errors="ignore")

    required = {"subject", "body"}
    missing = required - set(frame.columns)
    if missing:
        raise ValueError(f"Dataset is missing required columns: {sorted(missing)}")

    frame["subject"] = frame["subject"].map(clean_text)
    frame["body"] = frame["body"].map(clean_text)
    frame = frame[(frame["subject"].str.len() > 2) | (frame["body"].str.len() > 10)].copy()
    frame["text"] = (frame["subject"] + "\n" + frame["body"]).str.strip()
    frame["category"] = frame.apply(map_category, axis=1)
    if "language" not in frame:
        frame["language"] = "unknown"
    if "priority" not in frame:
        frame["priority"] = "normal"
    frame = frame.drop_duplicates(subset=["text"]).reset_index(drop=True)
    return frame[["text", "subject", "body", "category", "language", "priority"]]
