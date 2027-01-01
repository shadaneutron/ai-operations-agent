"""Document ingestion and hybrid retrieval.

Retrieval combines:
1. vector similarity from the configured embedding provider, and
2. lexical BM25-style term scoring over normalized Arabic/English tokens.

Scores are normalized per query and reranked with a small exact-phrase boost.
Every hit keeps document/chunk identifiers and score components so the UI can
show citations instead of an unexplained answer.
"""

from __future__ import annotations

import hashlib
import math
import re
from collections import Counter
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Document, DocumentChunk
from app.services.embeddings import cosine_similarity, get_embedding_provider
from app.services.text import expand_synonyms, normalize_text, tokenize

HEADING_RE = re.compile(r"^\s{0,3}#{1,6}\s+(.+)$", re.MULTILINE)


@dataclass
class TextChunk:
    content: str
    heading: str
    char_start: int
    char_end: int


def chunk_text(content: str, max_chars: int = 700, overlap: int = 90) -> list[TextChunk]:
    """Split on paragraph/heading boundaries first, then by length."""
    sections: list[tuple[str, int, str]] = []
    matches = list(HEADING_RE.finditer(content))
    if matches:
        for index, match in enumerate(matches):
            start = match.start()
            end = matches[index + 1].start() if index + 1 < len(matches) else len(content)
            sections.append((match.group(1).strip(), start, content[start:end]))
        if matches[0].start() > 0:
            sections.insert(0, ("", 0, content[: matches[0].start()]))
    else:
        sections = [("", 0, content)]

    chunks: list[TextChunk] = []
    for heading, section_start, section in sections:
        paragraphs = []
        cursor = 0
        for part in re.split(r"\n\s*\n", section):
            offset = section.find(part, cursor) if part else cursor
            paragraphs.append((part, section_start + max(offset, 0)))
            cursor = max(offset, 0) + len(part)
        current = ""
        current_start = section_start
        for paragraph, paragraph_start in paragraphs:
            paragraph = paragraph.strip()
            if not paragraph:
                continue
            if current and len(current) + len(paragraph) + 2 > max_chars:
                chunks.append(TextChunk(current, heading, current_start, current_start + len(current)))
                current = ""
            if len(paragraph) > max_chars:
                start = 0
                while start < len(paragraph):
                    piece = paragraph[start : start + max_chars].strip()
                    if piece:
                        chunks.append(
                            TextChunk(piece, heading, paragraph_start + start, paragraph_start + start + len(piece))
                        )
                    start += max_chars - overlap
            else:
                if not current:
                    current_start = paragraph_start
                current = f"{current}\n\n{paragraph}".strip()
        if current:
            chunks.append(TextChunk(current, heading, current_start, current_start + len(current)))
    return chunks or [TextChunk(content.strip(), "", 0, len(content.strip()))]


def ingest_document(
    db: Session,
    workspace_id: str,
    title: str,
    source: str,
    content: str,
    *,
    source_url: str = "",
    fetched_at: datetime | None = None,
    content_hash: str = "",
    language: str = "",
) -> Document:
    provider = get_embedding_provider()
    document = Document(
        workspace_id=workspace_id,
        title=title,
        source=source,
        source_url=source_url,
        fetched_at=fetched_at,
        content_hash=content_hash or hashlib.sha256(content.encode("utf-8")).hexdigest(),
        language=language,
        content=content,
    )
    db.add(document)
    db.flush()
    chunks = chunk_text(content)
    embeddings = provider.embed_many([f"{title}\n{chunk.heading}\n{chunk.content}" for chunk in chunks])
    for position, (chunk, embedding) in enumerate(zip(chunks, embeddings, strict=True)):
        db.add(
            DocumentChunk(
                workspace_id=workspace_id,
                document_id=document.id,
                position=position,
                content=chunk.content,
                embedding=embedding,
                embedding_provider=provider.name,
                heading=chunk.heading,
                char_start=chunk.char_start,
                char_end=chunk.char_end,
                token_count=len(tokenize(chunk.content)),
                chunk_metadata={
                    "source": source,
                    "source_url": source_url,
                    "title": title,
                    "position": position,
                },
            )
        )
    db.flush()
    return document


def _lexical_scores(query: str, chunks: list[DocumentChunk]) -> dict[str, float]:
    query_terms = Counter(expand_synonyms(tokenize(query)))
    if not query_terms or not chunks:
        return {}
    tokenized = {chunk.id: tokenize(f"{chunk.heading} {chunk.content}") for chunk in chunks}
    avg_length = sum(len(tokens) for tokens in tokenized.values()) / max(len(tokenized), 1)
    document_frequency = Counter()
    for tokens in tokenized.values():
        document_frequency.update(set(tokens))

    scores: dict[str, float] = {}
    k1, b = 1.5, 0.75
    for chunk in chunks:
        tokens = tokenized[chunk.id]
        frequencies = Counter(tokens)
        score = 0.0
        for term, query_count in query_terms.items():
            tf = frequencies.get(term, 0)
            if not tf:
                continue
            idf = math.log(1 + (len(chunks) - document_frequency[term] + 0.5) / (document_frequency[term] + 0.5))
            denominator = tf + k1 * (1 - b + b * len(tokens) / max(avg_length, 1))
            score += query_count * idf * (tf * (k1 + 1)) / denominator
        scores[chunk.id] = score
    return scores


def _normalize(scores: dict[str, float]) -> dict[str, float]:
    if not scores:
        return {}
    low, high = min(scores.values()), max(scores.values())
    if high == low:
        return {key: 1.0 if high > 0 else 0.0 for key in scores}
    return {key: (value - low) / (high - low) for key, value in scores.items()}


def search_documents(
    db: Session,
    workspace_id: str,
    query: str,
    limit: int = 5,
    preferred_sources: tuple[str, ...] = (),
) -> list[dict]:
    provider = get_embedding_provider()
    query_vector = provider.embed(query)
    chunks = db.scalars(select(DocumentChunk).where(DocumentChunk.workspace_id == workspace_id)).all()
    if not chunks:
        return []

    vector_raw = {chunk.id: max(0.0, cosine_similarity(query_vector, chunk.embedding)) for chunk in chunks}
    lexical_raw = _lexical_scores(query, chunks)
    vector_scores = _normalize(vector_raw)
    lexical_scores = _normalize(lexical_raw)
    normalized_query = normalize_text(query).strip()

    query_tokens = set(expand_synonyms(tokenize(query)))
    ranked = []
    for chunk in chunks:
        score = 0.55 * vector_scores.get(chunk.id, 0.0) + 0.45 * lexical_scores.get(chunk.id, 0.0)
        if normalized_query and normalized_query in normalize_text(chunk.content):
            score += 0.08
        # Title/heading overlap is a strong relevance signal for policy docs:
        # it keeps e.g. e-shop returns queries on the e-shop terms page
        # instead of a generic terms page that merely mentions shopping.
        title_tokens = set(tokenize(str(chunk.chunk_metadata.get("title", ""))))
        heading_tokens = set(tokenize(chunk.heading))
        if preferred_sources and str(chunk.chunk_metadata.get("source", "")) in preferred_sources:
            score += 0.15
        if query_tokens:
            score += 0.18 * len(query_tokens & title_tokens) / len(query_tokens)
            score += 0.10 * len(query_tokens & heading_tokens) / len(query_tokens)
        if score > 0.05:
            ranked.append((min(score, 1.0), chunk))
    ranked.sort(key=lambda item: item[0], reverse=True)

    results = []
    for score, chunk in ranked[:limit]:
        document = db.get(Document, chunk.document_id)
        results.append(
            {
                "document_id": chunk.document_id,
                "document_title": document.title if document else "",
                "chunk_id": chunk.id,
                "content": chunk.content,
                "score": round(score, 4),
                "vector_score": round(vector_raw.get(chunk.id, 0.0), 4),
                "lexical_score": round(lexical_raw.get(chunk.id, 0.0), 4),
                "heading": chunk.heading,
                "source_url": document.source_url if document else "",
                "document_source": document.source if document else "",
                "fetched_at": document.fetched_at.isoformat() if document and document.fetched_at else None,
                "char_start": chunk.char_start,
                "char_end": chunk.char_end,
                "embedding_provider": chunk.embedding_provider,
            }
        )
    return results
