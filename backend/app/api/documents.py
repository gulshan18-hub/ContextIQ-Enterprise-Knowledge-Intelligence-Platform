from __future__ import annotations

import hashlib
import logging
import uuid
from datetime import datetime
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.api.auth import get_current_user
from app.core.settings import get_settings
from app.db.models.document import Chunk, Document
from app.db.models.user import User
from app.db.session import get_db
from app.services.document_processing import (
    extract_text,
    sanitize_filename,
    split_into_chunks,
)
from app.services.providers import ProviderError, embed_texts

logger = logging.getLogger(__name__)
router = APIRouter()
MEDIA_TYPES = {
    ".pdf": "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".txt": "text/plain",
    ".md": "text/markdown",
}


class DocumentRead(BaseModel):
    id: int
    filename: str
    media_type: str
    size_bytes: int
    status: str
    chunk_count: int
    created_at: datetime


@router.get("", response_model=list[DocumentRead])
def list_documents(
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> list[DocumentRead]:
    rows = db.execute(
        select(Document, func.count(Chunk.id))
        .outerjoin(Chunk, Chunk.document_id == Document.id)
        .where(Document.organization_id == user.organization_id)
        .group_by(Document.id)
        .order_by(Document.created_at.desc(), Document.id.desc())
    ).all()
    return [
        DocumentRead(
            id=document.id,
            filename=document.filename,
            media_type=document.media_type,
            size_bytes=document.size_bytes,
            status=document.status,
            chunk_count=count,
            created_at=document.created_at,
        )
        for document, count in rows
    ]


@router.post(
    "/upload",
    response_model=DocumentRead,
    status_code=status.HTTP_201_CREATED,
)
def upload_document(
    file: Annotated[UploadFile, File()],
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> DocumentRead:
    try:
        filename = sanitize_filename(file.filename)
    except ValueError as error:
        raise HTTPException(status_code=415, detail=str(error)) from error

    settings = get_settings()
    max_bytes = settings.max_upload_size_mb * 1024 * 1024
    content = file.file.read(max_bytes + 1)
    if len(content) > max_bytes:
        raise HTTPException(status_code=413, detail="file exceeds the upload size limit")
    if not content:
        raise HTTPException(status_code=422, detail="uploaded file is empty")
    try:
        extracted = extract_text(filename, content)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error

    chunks = split_into_chunks(extracted)
    try:
        embeddings = embed_texts(chunks)
    except ProviderError as error:
        raise HTTPException(status_code=503, detail=str(error)) from error
    if embeddings is not None and len(embeddings) != len(chunks):
        raise HTTPException(status_code=503, detail="embedding provider returned invalid results")

    storage_key = uuid.uuid4().hex
    storage_root = settings.upload_dir.resolve()
    stored_path = storage_root / f"{storage_key}.bin"
    try:
        storage_root.mkdir(parents=True, exist_ok=True)
        with stored_path.open("xb") as stored_file:
            stored_file.write(content)
    except OSError as error:
        logger.exception("Could not store uploaded document")
        raise HTTPException(status_code=500, detail="could not store uploaded document") from error

    document = Document(
        organization_id=user.organization_id,
        uploaded_by_id=user.id,
        filename=filename,
        storage_key=storage_key,
        media_type=MEDIA_TYPES[Path(filename).suffix.lower()],
        size_bytes=len(content),
        sha256=hashlib.sha256(content).hexdigest(),
    )
    document.chunks = [
        Chunk(
            organization_id=user.organization_id,
            chunk_index=index,
            content=chunk,
            embedding=embeddings[index] if embeddings else None,
        )
        for index, chunk in enumerate(chunks)
    ]
    try:
        db.add(document)
        db.commit()
        db.refresh(document)
    except SQLAlchemyError as error:
        db.rollback()
        try:
            stored_path.unlink(missing_ok=True)
        except OSError:
            logger.exception("Could not remove an unindexed uploaded document")
        logger.exception("Could not index uploaded document")
        raise HTTPException(status_code=500, detail="could not index uploaded document") from error
    return DocumentRead(
        id=document.id,
        filename=document.filename,
        media_type=document.media_type,
        size_bytes=document.size_bytes,
        status=document.status,
        chunk_count=len(document.chunks),
        created_at=document.created_at,
    )


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(
    document_id: int,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> None:
    document = db.scalar(
        select(Document).where(
            Document.id == document_id,
            Document.organization_id == user.organization_id,
        )
    )
    if document is None:
        raise HTTPException(status_code=404, detail="document not found")
    settings = get_settings()
    storage_root = settings.upload_dir.resolve()
    stored_path = (storage_root / f"{document.storage_key}.bin").resolve()
    if stored_path.parent != storage_root:
        raise HTTPException(status_code=500, detail="invalid document storage reference")
    db.delete(document)
    try:
        db.commit()
    except SQLAlchemyError as error:
        db.rollback()
        logger.exception("Could not delete document record %s", document_id)
        raise HTTPException(status_code=500, detail="could not delete document") from error
    try:
        stored_path.unlink(missing_ok=True)
    except OSError as error:
        logger.exception("Could not remove stored document %s", document_id)
        raise HTTPException(status_code=500, detail="document was deleted but its file remains") from error
