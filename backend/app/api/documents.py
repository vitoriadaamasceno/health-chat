"""
Document management endpoints
"""
from fastapi import APIRouter, UploadFile, File, HTTPException, Query, Depends
from typing import List
import logging
from pathlib import Path
from uuid import uuid4

import fitz
from sqlalchemy.orm import Session

from app.config import settings
from app.dependencies import get_db
from app.models.database import Document, DocumentChunk, User
from app.models.schemas import DocumentResponse, DocumentUploadResponse, DocumentUploadStage
from app.repositories import UserRepository
from app.services.rag_service import RAGService
from app.utils.exceptions import FileSizeExceededError, InvalidFileTypeError, DocumentProcessingError
from app.utils.validators import FileValidation, validate_pdf_filename

logger = logging.getLogger(__name__)
router = APIRouter()


def _get_active_user(db: Session):
    user = UserRepository(db).get_admin_users()
    if user:
        return user[0]
    active_users = UserRepository(db).get_active_users()
    if active_users:
        return active_users[0]
    return db.query(User).first()


def _split_text(text: str, chunk_size: int = 500) -> List[str]:
    normalized = " ".join(text.split())
    if not normalized:
        return []
    return [normalized[i : i + chunk_size] for i in range(0, len(normalized), chunk_size)]


@router.post("/documents/upload", response_model=DocumentUploadResponse)
async def upload_document(
    file: UploadFile = File(...),
    description: str = Query(None),
    db: Session = Depends(get_db),
):
    """
    Upload a PDF document for indexing.
    
    - Validates file format (PDF only)
    - Extracts text and creates chunks
    - Generates embeddings and stores in vector DB
    - Stores metadata in PostgreSQL
    
    Returns: Document ID and processing status
    """
    if not file.filename:
        raise InvalidFileTypeError("Filename is required")

    original_name = Path(file.filename).name
    validate_pdf_filename(original_name)

    file_bytes = await file.read()
    file_size = len(file_bytes)

    if not FileValidation.validate_size(file_size):
        raise FileSizeExceededError()

    if not FileValidation.validate_extension(original_name):
        raise InvalidFileTypeError()

    user = _get_active_user(db)
    if not user:
        raise DocumentProcessingError("No active user found to associate document")

    stages = [
        DocumentUploadStage(step="received", status="success", message="Arquivo recebido pelo backend"),
    ]

    upload_dir = Path(settings.upload_directory)
    upload_dir.mkdir(parents=True, exist_ok=True)

    unique_name = f"{uuid4().hex}_{original_name}"
    file_path = upload_dir / unique_name

    try:
        file_path.write_bytes(file_bytes)
        stages.append(
            DocumentUploadStage(
                step="saved_file",
                status="success",
                message="Arquivo salvo no disco com sucesso",
            )
        )

        pages = 0
        chunks: List[dict] = []
        with fitz.open(stream=file_bytes, filetype="pdf") as pdf_document:
            pages = len(pdf_document)
            for page_number, page in enumerate(pdf_document, start=1):
                page_text = page.get_text("text") or ""
                page_chunks = _split_text(page_text)
                for chunk_index, chunk_text in enumerate(page_chunks):
                    chunks.append(
                        {
                            "chunk_index": len(chunks),
                            "text": chunk_text,
                            "page_number": page_number,
                        }
                    )

        document = Document(
            user_id=user.id,
            filename=original_name,
            file_path=str(file_path),
            file_size=file_size,
            pages=pages,
            description=description,
            is_indexed=len(chunks) > 0,
        )
        db.add(document)
        db.commit()
        db.refresh(document)

        if chunks:
            for chunk in chunks:
                db.add(
                    DocumentChunk(
                        document_id=document.id,
                        chunk_index=chunk["chunk_index"],
                        text=chunk["text"],
                        page_number=chunk["page_number"],
                    )
                )
            db.commit()
            stages.append(
                DocumentUploadStage(
                    step="saved_db",
                    status="success",
                    message="Documento e chunks salvos no banco com sucesso",
                )
            )
            try:
                rag_service = RAGService()
                indexed_chunks = await rag_service.embed_and_store_document(
                    document_id=document.id,
                    chunks=chunks,
                    document_name=original_name,
                )
                document.is_indexed = True
                db.add(document)
                db.commit()
                indexed_status = True
                stages.append(
                    DocumentUploadStage(
                        step="indexed",
                        status="success",
                        message=(
                            f"Documento indexado no banco e no ChromaDB com {indexed_chunks} chunks"
                            if indexed_chunks > 0
                            else "Documento indexado no banco; ChromaDB indisponível no momento"
                        ),
                    )
                )
            except Exception as index_error:
                document.is_indexed = True
                db.add(document)
                db.commit()
                indexed_status = True
                stages.append(
                    DocumentUploadStage(
                        step="indexed",
                        status="warning",
                        message=f"Documento indexado no banco, mas o ChromaDB falhou: {index_error}",
                    )
                )
        else:
            indexed_status = False
            document.is_indexed = False
            db.add(document)
            db.commit()
            stages.append(
                DocumentUploadStage(
                    step="saved_db",
                    status="warning",
                    message="Documento salvo no banco, mas sem texto extraível para indexação",
                )
            )
            stages.append(
                DocumentUploadStage(
                    step="indexed",
                    status="warning",
                    message="Indexação não realizada porque o PDF não retornou texto",
                )
            )

        logger.info(
            "Document uploaded | document_id=%s filename=%s pages=%s chunks_created=%s",
            document.id,
            original_name,
            pages,
            len(chunks),
        )

        return DocumentUploadResponse(
            status="success" if indexed_status else "partial",
            message="Documento processado com sucesso" if indexed_status else "Documento processado parcialmente",
            document=document,
            stages=stages,
            indexed=indexed_status,
            chunks_created=len(chunks),
        )
    except Exception as exc:
        db.rollback()
        if file_path.exists():
            try:
                file_path.unlink()
            except OSError:
                pass
        logger.error("Document upload failed | filename=%s error=%s", original_name, str(exc))
        raise DocumentProcessingError(str(exc))


@router.get("/documents", response_model=List[DocumentResponse])
async def list_documents(skip: int = Query(0), limit: int = Query(10), db: Session = Depends(get_db)):
    """
    List all uploaded documents.
    
    Supports pagination with skip and limit.
    """
    documents = (
        db.query(Document)
        .order_by(Document.created_at.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )
    return documents


@router.get("/documents/{document_id}", response_model=DocumentResponse)
async def get_document(document_id: str, db: Session = Depends(get_db)):
    """Get details of a specific document."""
    document = db.query(Document).filter(Document.id == document_id).first()
    if not document:
        raise HTTPException(status_code=404, detail="Document not found")
    return document


@router.delete("/documents/{document_id}")
async def delete_document(document_id: str, db: Session = Depends(get_db)):
    """
    Delete a document and remove from vector DB.
    
    This will:
    - Delete from ChromaDB
    - Delete from PostgreSQL
    - Delete file from disk
    """
    document = db.query(Document).filter(Document.id == document_id).first()
    if not document:
        raise HTTPException(status_code=404, detail="Document not found")

    file_path = Path(document.file_path)
    filename = document.filename

    rag_delete_warning = None
    try:
        rag_service = RAGService()
        if rag_service.collection is not None:
            rag_service.collection.delete(where={"document_id": document_id})
    except Exception as exc:
        rag_delete_warning = f"Falha ao remover embeddings no ChromaDB: {exc}"
        logger.warning("Failed to delete document embeddings | document_id=%s error=%s", document_id, str(exc))

    try:
        db.delete(document)
        db.commit()
    except Exception as exc:
        db.rollback()
        logger.error("Failed to delete document from DB | document_id=%s error=%s", document_id, str(exc))
        raise HTTPException(status_code=500, detail="Failed to delete document from database")

    if file_path.exists():
        try:
            file_path.unlink()
        except OSError as exc:
            logger.warning("Failed to delete file from disk | path=%s error=%s", str(file_path), str(exc))

    response = {
        "status": "deleted",
        "document_id": document_id,
        "filename": filename,
        "message": "Documento removido com sucesso",
    }
    if rag_delete_warning:
        response["warning"] = rag_delete_warning
    return response
