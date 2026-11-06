from __future__ import annotations

import math
import re
from collections import Counter

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.settings import get_settings
from app.db.models.document import Chunk, Document
from app.services.providers import embed_texts

STOP_WORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "for", "from",
    "how", "in", "is", "it", "of", "on", "or", "that", "the", "this",
    "to", "was", "what", "when", "where", "which", "who", "why", "with",
}


def _terms(text: str) -> list[str]:
    return [
        term
        for term in re.findall(r"[\w'-]{2,}", text.casefold())
        if term not in STOP_WORDS
    ]


def _cosine(left: list[float], right: list[float]) -> float:
    if len(left) != len(right):
        return 0.0
    numerator = sum(a * b for a, b in zip(left, right))
    denominator = math.sqrt(sum(a * a for a in left)) * math.sqrt(
        sum(b * b for b in right)
    )
    return numerator / denominator if denominator else 0.0


def retrieve(
    db: Session,
    organization_id: int,
    query: str,
    top_k: int | None = None,
) -> list[tuple[Chunk, Document, float]]:
    terms = _terms(query)
    if not terms:
        return []
    statement = (
        select(Chunk, Document)
        .join(Document, Chunk.document_id == Document.id)
        .where(
            Chunk.organization_id == organization_id,
            Document.organization_id == organization_id,
        )
    )
    rows = db.execute(statement).all()
    query_vector: list[float] | None = None
    vectors = embed_texts([query])
    if vectors:
        query_vector = vectors[0]

    query_counts = Counter(terms)
    scored: list[tuple[Chunk, Document, float]] = []
    for chunk, document in rows:
        content = chunk.content.casefold()
        content_counts = Counter(_terms(content))
        lexical = sum(1 for term in query_counts if content_counts[term]) / len(
            query_counts
        )
        if lexical == 0 and not (query_vector and chunk.embedding):
            continue
        score = lexical
        if query_vector and chunk.embedding:
            score = 0.5 * score + 0.5 * max(0.0, _cosine(query_vector, chunk.embedding))
        scored.append((chunk, document, score))
    scored.sort(key=lambda result: (result[2], -result[0].chunk_index), reverse=True)
    limit = top_k or get_settings().retrieval_top_k
    return scored[:limit]
