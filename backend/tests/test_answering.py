from __future__ import annotations

from app.db.models.document import Chunk, Document
import app.services.answering as answering


def test_answer_discards_unretrieved_citations(monkeypatch) -> None:
    chunk = Chunk(
        id=1,
        document_id=1,
        organization_id=1,
        chunk_index=0,
        content="Employees receive twenty days of annual leave.",
    )
    document = Document(
        id=1,
        organization_id=1,
        uploaded_by_id=1,
        filename="leave-policy.txt",
        storage_key="a" * 32,
        media_type="text/plain",
        size_bytes=47,
        sha256="b" * 64,
    )
    monkeypatch.setattr(
        answering,
        "generate_answer",
        lambda _question, _passages: "Employees receive one hundred days [99].",
    )

    answer, citations = answering.answer_question(
        "How many days of annual leave do employees receive?",
        [(chunk, document, 1.0)],
    )

    assert "one hundred days" not in answer
    assert "twenty days" in answer
    assert "[1]" in answer
    assert [citation["index"] for citation in citations] == [1]
