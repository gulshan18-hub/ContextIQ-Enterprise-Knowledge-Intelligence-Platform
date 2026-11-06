from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.orm import Session

from app.api.auth import get_current_user
from app.core.settings import get_settings
from app.db.models.document import Chunk, Document
from app.db.models.user import User
from app.db.session import get_db
from app.services.answering import answer_question
from app.services.providers import ProviderError
from app.services.retrieval import retrieve

router = APIRouter()


class QueryRequest(BaseModel):
    question: str = Field(min_length=3, max_length=2000)
    top_k: int | None = Field(default=None, ge=1, le=20)

    @field_validator("question")
    @classmethod
    def require_question_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("question cannot be blank")
        return value


class CitationRead(BaseModel):
    index: int
    document_id: int
    filename: str
    chunk_id: int
    text: str


class QueryResponse(BaseModel):
    answer: str
    citations: list[CitationRead]
    retrieval_mode: str


class SearchResult(BaseModel):
    chunk_id: int
    document_id: int
    filename: str
    text: str
    score: float


class SearchResponse(BaseModel):
    results: list[SearchResult]
    retrieval_mode: str


def _retrieve(
    question: str,
    top_k: int | None,
    user: User,
    db: Session,
) -> list[tuple[Chunk, Document, float]]:
    try:
        return retrieve(db, user.organization_id, question, top_k)
    except ProviderError as error:
        raise HTTPException(status_code=503, detail=str(error)) from error


def _retrieval_mode() -> str:
    settings = get_settings()
    if settings.embedding_provider:
        return "hybrid"
    return "keyword"


@router.post("/query", response_model=QueryResponse)
def ask_question(
    payload: QueryRequest,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> QueryResponse:
    results = _retrieve(payload.question, payload.top_k, user, db)
    try:
        answer, citations = answer_question(payload.question, results)
    except ProviderError as error:
        raise HTTPException(status_code=503, detail=str(error)) from error
    return QueryResponse(
        answer=answer,
        citations=citations,
        retrieval_mode=_retrieval_mode(),
    )


@router.post("/search", response_model=SearchResponse)
def search_documents(
    payload: QueryRequest,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> SearchResponse:
    results = _retrieve(payload.question, payload.top_k, user, db)
    return SearchResponse(
        results=[
            SearchResult(
                chunk_id=chunk.id,
                document_id=document.id,
                filename=document.filename,
                text=chunk.content,
                score=score,
            )
            for chunk, document, score in results
        ],
        retrieval_mode=_retrieval_mode(),
    )
