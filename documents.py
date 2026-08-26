from io import BytesIO
from pathlib import Path
from uuid import uuid4

from fastapi import HTTPException, UploadFile
from pypdf import PdfReader
from pypdf.errors import PdfReadError
from sqlalchemy.orm import Session

from capability_matching import invalidate_matches_for_document
from approved_solutions import invalidate_solution_grounding_for_document
from models import CompanyDocument, DocumentChunk
from schemas import (
    DocumentChunkResponse,
    DocumentDeleteResponse,
    DocumentDetailResponse,
    DocumentExtractionStatus,
    DocumentListItem,
)

MAX_UPLOAD_BYTES = 10 * 1024 * 1024
MIN_EXTRACTED_CHARS = 40
MAX_CHUNK_CHARS = 1500
UPLOAD_DIR = Path(__file__).resolve().parent / "data" / "uploads"


def _ensure_upload_dir() -> None:
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)


def _is_pdf(filename: str | None, content: bytes) -> bool:
    name = (filename or "").lower()
    return name.endswith(".pdf") and content.startswith(b"%PDF")


def _chunk_text(text: str, page_number: int, start_index: int) -> tuple[list[tuple[int, int, str]], int]:
    chunks: list[tuple[int, int, str]] = []
    remaining = text.strip()
    index = start_index
    while remaining:
        if len(remaining) <= MAX_CHUNK_CHARS:
            piece = remaining
            remaining = ""
        else:
            piece = remaining[:MAX_CHUNK_CHARS]
            cut = max(piece.rfind("\n\n"), piece.rfind("\n"), piece.rfind(" "))
            if cut < MAX_CHUNK_CHARS // 3:
                cut = MAX_CHUNK_CHARS
            piece = remaining[:cut]
            remaining = remaining[cut:].lstrip()
        cleaned = piece.strip()
        if cleaned:
            chunks.append((index, page_number, cleaned))
            index += 1
    return chunks, index


def extract_pdf_chunks(content: bytes) -> tuple[int, list[tuple[int, int, str]]]:
    try:
        reader = PdfReader(BytesIO(content))
    except (PdfReadError, ValueError) as exc:
        raise HTTPException(
            status_code=422,
            detail="文档解析失败，请确认 PDF 包含可提取文本后重试。",
        ) from exc

    page_count = len(reader.pages)
    extracted: list[tuple[int, int, str]] = []
    chunk_index = 0
    total_chars = 0
    for page_number, page in enumerate(reader.pages, start=1):
        try:
            page_text = page.extract_text() or ""
        except Exception:
            page_text = ""
        page_chunks, chunk_index = _chunk_text(page_text, page_number, chunk_index)
        extracted.extend(page_chunks)
        total_chars += len(page_text.strip())

    if total_chars < MIN_EXTRACTED_CHARS or not extracted:
        raise HTTPException(
            status_code=422,
            detail="文档解析失败，请确认 PDF 包含可提取文本后重试。",
        )
    return page_count, extracted


def to_list_item(document: CompanyDocument, chunk_count: int) -> DocumentListItem:
    return DocumentListItem(
        id=document.id,
        original_filename=document.original_filename,
        file_size=document.file_size,
        page_count=document.page_count,
        extraction_status=DocumentExtractionStatus(document.extraction_status),
        chunk_count=chunk_count,
        created_at=document.created_at,
    )


def list_documents(db: Session) -> list[DocumentListItem]:
    documents = (
        db.query(CompanyDocument).order_by(CompanyDocument.created_at.desc()).all()
    )
    items: list[DocumentListItem] = []
    for document in documents:
        chunk_count = (
            db.query(DocumentChunk)
            .filter(DocumentChunk.document_id == document.id)
            .count()
        )
        items.append(to_list_item(document, chunk_count))
    return items


def get_document_detail(db: Session, document_id: int) -> DocumentDetailResponse:
    document = (
        db.query(CompanyDocument).filter(CompanyDocument.id == document_id).first()
    )
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found")
    chunks = (
        db.query(DocumentChunk)
        .filter(DocumentChunk.document_id == document_id)
        .order_by(DocumentChunk.chunk_index.asc())
        .all()
    )
    return DocumentDetailResponse(
        **to_list_item(document, len(chunks)).model_dump(),
        chunks=[
            DocumentChunkResponse(
                chunk_index=chunk.chunk_index,
                page_number=chunk.page_number,
                text=chunk.text,
            )
            for chunk in chunks
        ],
    )


def create_document_from_upload(db: Session, upload: UploadFile) -> DocumentListItem:
    filename = upload.filename or "document.pdf"
    content = upload.file.read()
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=400, detail="PDF 文件不能超过 10 MB。")
    if not content:
        raise HTTPException(status_code=400, detail="请选择要上传的 PDF 文件。")
    if not _is_pdf(filename, content):
        raise HTTPException(status_code=400, detail="仅支持 PDF 文件。")

    page_count, chunks = extract_pdf_chunks(content)

    _ensure_upload_dir()
    stored_filename = f"{uuid4().hex}.pdf"
    stored_path = UPLOAD_DIR / stored_filename
    stored_path.write_bytes(content)

    document = CompanyDocument(
        original_filename=Path(filename).name,
        stored_filename=stored_filename,
        file_size=len(content),
        page_count=page_count,
        extraction_status=DocumentExtractionStatus.parsed.value,
    )
    db.add(document)
    try:
        db.flush()
        for chunk_index, page_number, text in chunks:
            db.add(
                DocumentChunk(
                    document_id=document.id,
                    chunk_index=chunk_index,
                    page_number=page_number,
                    text=text,
                )
            )
        db.commit()
        db.refresh(document)
    except Exception:
        db.rollback()
        stored_path.unlink(missing_ok=True)
        raise
    return to_list_item(document, len(chunks))


def delete_document(db: Session, document_id: int) -> DocumentDeleteResponse:
    document = (
        db.query(CompanyDocument).filter(CompanyDocument.id == document_id).first()
    )
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found")
    stored_path = UPLOAD_DIR / document.stored_filename
    invalidate_solution_grounding_for_document(db, document_id)
    invalidate_matches_for_document(db, document_id)
    db.query(DocumentChunk).filter(DocumentChunk.document_id == document_id).delete(
        synchronize_session=False
    )
    db.delete(document)
    db.commit()
    if stored_path.is_file():
        stored_path.unlink()
    return DocumentDeleteResponse(document_id=document_id, deleted=True)
