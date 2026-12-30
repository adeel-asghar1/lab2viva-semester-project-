"""Document processing service for Lab2Viva (Stage 1).

Handles file validation, text extraction from PDF/DOCX/TXT,
chunking, and persistence to SQLite. Independent of Streamlit.
"""

import hashlib
import io
import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

import fitz  # PyMuPDF
from docx import Document as DocxDocument
from docx.opc.exceptions import PackageNotFoundError

from lab2viva.database import DB_PATH, UPLOAD_DIR, get_connection, init_db
from lab2viva.services.rag_service import RAGService

MAX_FILE_SIZE = 15 * 1024 * 1024  # 15 MB
SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".txt"}

CHUNK_SIZE = 900
CHUNK_OVERLAP = 150


@dataclass
class ExtractedChunk:
    """A single text chunk with source metadata."""

    chunk_index: int
    content: str
    page_number: Optional[int]
    source_location: str


@dataclass
class ProcessedDocument:
    """Result of processing an uploaded document."""

    filename: str
    original_name: str
    file_type: str
    content_hash: str
    storage_path: str
    char_count: int
    chunks: list[ExtractedChunk]
    status: str
    error: Optional[str] = None


class DocumentError(Exception):
    """Raised when a document cannot be processed."""


def compute_sha256(data: bytes) -> str:
    """Return the SHA-256 hex digest of the given bytes."""
    return hashlib.sha256(data).hexdigest()


def sanitize_storage_filename(original_name: str) -> str:
    """Generate a safe, unique storage filename that cannot collide or traverse."""
    safe = re.sub(r"[^A-Za-z0-9._-]", "_", original_name)
    if not safe or safe in {".", ".."}:
        safe = "document"
    return f"{compute_sha256(safe.encode())[:16]}_{safe}"


def is_within_upload_dir(file_path: Path, upload_dir: Path = UPLOAD_DIR) -> bool:
    """Check that a resolved path lies inside the upload directory."""
    try:
        resolved = file_path.resolve()
        upload_resolved = upload_dir.resolve()
        return str(resolved).startswith(str(upload_resolved) + os.sep)
    except (OSError, ValueError):
        return False


def validate_upload(data: bytes, original_name: str) -> str:
    """Validate raw upload bytes and return the detected file extension.

    Raises DocumentError for any validation failure.
    """
    if not data:
        raise DocumentError("The uploaded file is empty.")

    if len(data) > MAX_FILE_SIZE:
        raise DocumentError(
            f"File exceeds the 15 MB size limit ({len(data) / 1024 / 1024:.1f} MB)."
        )

    suffix = Path(original_name).suffix.lower()
    if suffix not in SUPPORTED_EXTENSIONS:
        raise DocumentError(
            f"Unsupported file type '{suffix}'. "
            f"Supported formats: {', '.join(sorted(SUPPORTED_EXTENSIONS))}."
        )

    return suffix


def extract_pdf(data: bytes, original_name: str) -> tuple[str, list[ExtractedChunk]]:
    """Extract text from a PDF, page by page.

    Returns (full_text, chunks) where each chunk carries its page number.
    Raises DocumentError on corrupted/encrypted/empty PDFs.
    """
    try:
        doc = fitz.open(stream=data, filetype="pdf")
    except Exception as exc:
        raise DocumentError(f"Unable to open PDF: {exc}") from exc

    if doc.is_encrypted:
        try:
            doc.authenticate("")
        except Exception:
            doc.close()
            raise DocumentError("PDF is encrypted and could not be opened.")

    pages_text: list[tuple[int, str]] = []
    for page_number in range(len(doc)):
        try:
            page = doc[page_number]
            text = page.get_text()
        except Exception:
            continue
        if text and text.strip():
            pages_text.append((page_number + 1, text.strip()))

    doc.close()

    if not pages_text:
        raise DocumentError(
            "No extractable text found in the PDF. "
            "This may be a scanned document requiring OCR."
        )

    chunks: list[ExtractedChunk] = []
    full_parts: list[str] = []
    chunk_index = 0

    for page_number, page_text in pages_text:
        full_parts.append(page_text)
        page_chunks = _chunk_text(page_text, chunk_index, page_number, str(page_number))
        chunks.extend(page_chunks)
        chunk_index = chunks[-1].chunk_index + 1 if page_chunks else chunk_index

    return "\n".join(full_parts), chunks


def extract_docx(data: bytes, original_name: str) -> tuple[str, list[ExtractedChunk]]:
    """Extract text from a DOCX, including paragraphs and tables."""
    try:
        doc = DocxDocument(io.BytesIO(data))
    except PackageNotFoundError as exc:
        raise DocumentError("Invalid DOCX file.") from exc
    except Exception as exc:
        raise DocumentError(f"Unable to open DOCX: {exc}") from exc

    paragraphs: list[tuple[int, str]] = []
    for i, para in enumerate(doc.paragraphs):
        text = para.text.strip()
        if text:
            paragraphs.append((i + 1, text))

    tables_text: list[tuple[int, str]] = []
    table_index = 0
    for table in doc.tables:
        table_index += 1
        rows: list[str] = []
        for row in table.rows:
            cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
            if cells:
                rows.append(" | ".join(cells))
        if rows:
            tables_text.append((table_index, " ; ".join(rows)))

    all_blocks: list[tuple[int, str, str]] = []
    for para_num, text in paragraphs:
        all_blocks.append((para_num, text, f"paragraph {para_num}"))
    for table_num, text in tables_text:
        all_blocks.append((table_num, text, f"table {table_num}"))

    if not all_blocks:
        raise DocumentError("No extractable text found in the DOCX file.")

    chunks: list[ExtractedChunk] = []
    full_parts: list[str] = []
    chunk_index = 0

    for ref_num, text, location in all_blocks:
        full_parts.append(text)
        block_chunks = _chunk_text(text, chunk_index, None, location)
        chunks.extend(block_chunks)
        chunk_index = chunks[-1].chunk_index + 1 if block_chunks else chunk_index

    return "\n".join(full_parts), chunks


def extract_txt(data: bytes, original_name: str) -> tuple[str, list[ExtractedChunk]]:
    """Extract text from a UTF-8 TXT file."""
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise DocumentError(
            "Unable to decode the file as UTF-8 text."
        ) from exc

    if not text.strip():
        raise DocumentError("The text file is empty.")

    lines = text.split("\n")
    chunks: list[ExtractedChunk] = []
    full_parts: list[str] = []
    chunk_index = 0

    current_line = 1
    for line in lines:
        stripped = line.rstrip("\r")
        if stripped.strip():
            full_parts.append(stripped)
            line_chunks = _chunk_text(
                stripped, chunk_index, None, f"line {current_line}"
            )
            chunks.extend(line_chunks)
            chunk_index = chunks[-1].chunk_index + 1 if line_chunks else chunk_index
        current_line += 1

    if not chunks:
        raise DocumentError("No usable content found in the text file.")

    return "\n".join(full_parts), chunks


def _chunk_text(
    text: str,
    start_index: int,
    page_number: Optional[int],
    source_location: str,
) -> list[ExtractedChunk]:
    """Split text into overlapping chunks of approximately CHUNK_SIZE characters.

    Prefers paragraph and sentence boundaries. Never returns empty chunks.
    """
    if not text or not text.strip():
        return []

    text = text.strip()
    chunks: list[ExtractedChunk] = []
    index = start_index
    pos = 0

    while pos < len(text):
        end = min(pos + CHUNK_SIZE, len(text))
        piece = text[pos:end]

        # Try to extend to a sentence/paragraph boundary if not at the end.
        if end < len(text):
            boundary = _find_boundary(text, end)
            if boundary is not None and boundary > pos:
                end = boundary
                piece = text[pos:end]

        piece = piece.strip()
        if not piece:
            pos = end
            continue

        location = source_location
        if page_number is not None:
            location = f"page {page_number}"

        chunks.append(
            ExtractedChunk(
                chunk_index=index,
                content=piece,
                page_number=page_number,
                source_location=location,
            )
        )
        index += 1

        # Move forward with overlap.
        if end >= len(text):
            break
        pos = max(end - CHUNK_OVERLAP, pos + 1)

    return chunks


def _find_boundary(text: str, end: int) -> Optional[int]:
    """Find the nearest sentence/paragraph boundary at or before `end`."""
    search_end = min(end + 200, len(text))
    window = text[end:search_end]
    for match in re.finditer(r"[.!?]\s+|\n\n", window):
        return end + match.start()
    return None


def process_upload(
    data: bytes,
    original_name: str,
    upload_dir: Path = UPLOAD_DIR,
    db_path: Path | str = DB_PATH,
) -> ProcessedDocument:
    """Validate, hash, extract, chunk, store, and persist an uploaded document.

    Uses a database transaction and removes the stored file on failure to
    avoid orphaned records or files.
    """
    init_db(db_path)
    file_type = validate_upload(data, original_name)
    content_hash = compute_sha256(data)

    conn = get_connection(db_path)
    try:
        existing = conn.execute(
            "SELECT id FROM documents WHERE content_hash = ?",
            (content_hash,),
        ).fetchone()
        if existing is not None:
            raise DocumentError(
                "A document with identical content has already been uploaded."
            )

        storage_name = sanitize_storage_filename(original_name)
        storage_path = upload_dir / storage_name

        if not is_within_upload_dir(storage_path, upload_dir):
            raise DocumentError("Unsafe storage path detected.")

        upload_dir.mkdir(parents=True, exist_ok=True)

        try:
            status = "processed"
            error: Optional[str] = None

            if file_type == ".pdf":
                full_text, chunks = extract_pdf(data, original_name)
            elif file_type == ".docx":
                full_text, chunks = extract_docx(data, original_name)
            else:
                full_text, chunks = extract_txt(data, original_name)

            # Persist the stored file only after successful extraction.
            storage_path.write_bytes(data)

            cursor = conn.execute(
                """
                INSERT INTO documents
                    (filename, original_name, file_type, content_hash,
                     storage_path, processing_status, char_count)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    storage_name,
                    original_name,
                    file_type.lstrip("."),
                    content_hash,
                    str(storage_path),
                    status,
                    len(full_text),
                ),
            )
            document_id = cursor.lastrowid

            for chunk in chunks:
                conn.execute(
                    """
                    INSERT INTO document_chunks
                        (document_id, chunk_index, content, page_number, source_location)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (
                        document_id,
                        chunk.chunk_index,
                        chunk.content,
                        chunk.page_number,
                        chunk.source_location,
                    ),
                )

            conn.commit()

            # Auto-index the document for RAG retrieval (graceful failure).
            try:
                rag = RAGService(db_path=db_path)
                rag.index_document(document_id)
            except Exception:
                # Indexing failure does not roll back the upload.
                try:
                    conn.execute(
                        "UPDATE documents SET indexing_status = 'failed' WHERE id = ?",
                        (document_id,),
                    )
                    conn.commit()
                except Exception:
                    pass
        except Exception:
            # Remove any partially stored file.
            try:
                if storage_path.exists():
                    storage_path.unlink()
            except OSError:
                pass
            conn.rollback()
            raise

        return ProcessedDocument(
            filename=storage_name,
            original_name=original_name,
            file_type=file_type.lstrip("."),
            content_hash=content_hash,
            storage_path=str(storage_path),
            char_count=len(full_text),
            chunks=chunks,
            status=status,
            error=error,
        )
    finally:
        conn.close()


def list_documents(db_path: Path | str = DB_PATH) -> list[dict]:
    """Return all uploaded documents with chunk counts."""
    conn = get_connection(db_path)
    try:
        rows = conn.execute(
            """
            SELECT d.id, d.filename, d.original_name, d.file_type,
                   d.content_hash, d.storage_path,
                   d.processing_status, d.char_count, d.uploaded_at,
                   COUNT(c.id) AS chunk_count
            FROM documents d
            LEFT JOIN document_chunks c ON c.document_id = d.id
            GROUP BY d.id
            ORDER BY d.uploaded_at DESC
            """
        ).fetchall()
        return [dict(row) for row in rows]
    finally:
        conn.close()


def get_document(document_id: int, db_path: Path | str = DB_PATH) -> Optional[dict]:
    """Return a single document record by ID."""
    conn = get_connection(db_path)
    try:
        row = conn.execute(
            "SELECT * FROM documents WHERE id = ?",
            (document_id,),
        ).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def get_chunks(document_id: int, db_path: Path | str = DB_PATH) -> list[dict]:
    """Return all chunks for a document, ordered by chunk_index."""
    conn = get_connection(db_path)
    try:
        rows = conn.execute(
            """
            SELECT id, chunk_index, content, page_number, source_location
            FROM document_chunks
            WHERE document_id = ?
            ORDER BY chunk_index
            """,
            (document_id,),
        ).fetchall()
        return [dict(row) for row in rows]
    finally:
        conn.close()


def delete_document(
    document_id: int,
    db_path: Path | str = DB_PATH,
    upload_dir: Path = UPLOAD_DIR,
) -> bool:
    """Delete a document, its chunks, and its stored file."""
    init_db(db_path)
    conn = get_connection(db_path)
    try:
        doc = get_document(document_id, db_path)
        if doc is None:
            return False

        conn.execute("DELETE FROM document_chunks WHERE document_id = ?", (document_id,))
        conn.execute("DELETE FROM documents WHERE id = ?", (document_id,))
        conn.commit()

        storage_path = Path(doc["storage_path"]) if doc.get("storage_path") else None
        if storage_path and is_within_upload_dir(storage_path, upload_dir):
            try:
                if storage_path.exists():
                    storage_path.unlink()
            except OSError:
                pass

        return True
    finally:
        conn.close()


def index_all_documents_if_needed(db_path: Path | str = DB_PATH) -> dict[str, int]:
    """Index all documents that need indexing.

    Thin wrapper around RAGService to keep document_service independent
    of indexing internals while providing a convenient entry point.
    """
    rag = RAGService(db_path=db_path)
    return rag.index_all_documents()
