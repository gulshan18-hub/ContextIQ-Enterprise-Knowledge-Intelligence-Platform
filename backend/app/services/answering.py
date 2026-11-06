from __future__ import annotations

import re

from app.db.models.document import Chunk, Document
from app.services.providers import generate_answer
from app.services.retrieval import _terms

CITATION_PATTERN = re.compile(r"\[(\d+)\]")


def _local_answer(question: str, passages: list[tuple[int, str]]) -> str:
    terms = set(_terms(question))
    selected: list[str] = []
    for index, passage in passages:
        sentences = re.split(r"(?<=[.!?])\s+", passage)
        matching = [
            (
                len(terms.intersection(_terms(sentence))),
                sentence.strip(),
            )
            for sentence in sentences
            if sentence.strip()
        ]
        matching = [candidate for candidate in matching if candidate[0] > 0]
        if matching:
            best_sentence = max(matching, key=lambda candidate: candidate[0])[1]
            selected.append(f"{best_sentence} [{index}]")
        if len(selected) == 3:
            break
    if selected:
        return " ".join(selected)
    return "I could not find a passage that directly answers this question."


def answer_question(
    question: str,
    results: list[tuple[Chunk, Document, float]],
) -> tuple[str, list[dict[str, int | str]]]:
    passages = [(index, chunk.content) for index, (chunk, _, _) in enumerate(results, 1)]
    raw_answer = generate_answer(question, passages)
    if raw_answer is None:
        raw_answer = _local_answer(question, passages)

    allowed = {str(index) for index in range(1, len(results) + 1)}
    valid_citations = {
        citation for citation in CITATION_PATTERN.findall(raw_answer) if citation in allowed
    }
    answer = CITATION_PATTERN.sub(
        lambda match: match.group(0) if match.group(1) in allowed else "",
        raw_answer,
    ).strip()
    if not valid_citations:
        raw_answer = _local_answer(question, passages)
        valid_citations = set(CITATION_PATTERN.findall(raw_answer))
        answer = raw_answer
    citations = [
        {
            "index": index,
            "document_id": results[index - 1][1].id,
            "filename": results[index - 1][1].filename,
            "chunk_id": results[index - 1][0].id,
            "text": results[index - 1][0].content,
        }
        for index in sorted(int(value) for value in valid_citations)
    ]
    return answer, citations
