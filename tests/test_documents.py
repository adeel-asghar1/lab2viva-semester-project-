"""Tests for Lab2Viva Stage 1 document processing."""

import io
import os
import tempfile
from pathlib import Path

import fitz
import pytest
from docx import Document as DocxDocument

from lab2viva.database import DB_PATH, get_connection
from lab2viva.services.document_service import (
    UPLOAD_DIR,
    compute_sha256,
    delete_document,
    extract_docx,
    extract_pdf,
    extract_txt,
    get_chunks,
    get_document,
    list_documents,
    process_upload,
    validate_upload,
)


@pytest.fixture
def tmp_env(tmp_path):
    """Provide a temporary upload dir and temp database path."""
    upload_dir = tmp_path / "uploads"
    db_path = tmp_path / "test.db"
    yield upload_dir, db_path


def make_pdf(path, pages):
    """Create a sample PDF with the given page texts."""
    doc = fitz.open()
    for text in pages:
        page = doc.new_page()
        page.insert_text((72, 72), text)
    doc.save(str(path))
    doc.close()


def make_docx(path, paragraphs, tables=None):
    """Create a sample DOCX with paragraphs and optional tables."""
    doc = DocxDocument()
    for text in paragraphs:
        doc.add_paragraph(text)
    if tables:
        for table_rows in tables:
            nrows = len(table_rows)
            ncols = max(len(r) for r in table_rows)
            t = doc.add_table(rows=nrows, cols=ncols)
            for ri, row_cells in enumerate(table_rows):
                for ci, cell_text in enumerate(row_cells):
                    t.cell(ri, ci).text = cell_text
    doc.save(str(path))


# ---- Validation ----

def test_validate_upload_rejects_empty(tmp_env):
    with pytest.raises(Exception):
        validate_upload(b"", "empty.txt")


def test_validate_upload_rejects_oversized(tmp_env):
    data = b"x" * (16 * 1024 * 1024)
    with pytest.raises(Exception):
        validate_upload(data, "big.txt")


def test_validate_upload_rejects_unsupported(tmp_env):
    with pytest.raises(Exception):
        validate_upload(b"hello", "file.xyz")


def test_validate_upload_accepts(tmp_env):
    assert validate_upload(b"hello world", "a.txt") == ".txt"
    assert validate_upload(b"hello world", "a.pdf") == ".pdf"
    assert validate_upload(b"hello world", "a.docx") == ".docx"


# ---- PDF extraction ----

def test_extract_pdf_preserves_pages(tmp_env):
    with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tf:
        pdf_path = tf.name
    try:
        make_pdf(pdf_path, ["First page content.", "Second page content."])
        with open(pdf_path, "rb") as f:
            data = f.read()
        text, chunks = extract_pdf(data, "sample.pdf")
        assert "First page content." in text
        assert "Second page content." in text
        pages = {c.page_number for c in chunks if c.page_number}
        assert pages == {1, 2}
    finally:
        os.unlink(pdf_path)


def test_extract_pdf_ignores_blank_pages(tmp_env):
    with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tf:
        pdf_path = tf.name
    try:
        doc = fitz.open()
        doc.new_page()  # blank page 1
        page = doc.new_page()
        page.insert_text((72, 72), "Real content")
        doc.save(pdf_path)
        doc.close()
        with open(pdf_path, "rb") as f:
            data = f.read()
        text, chunks = extract_pdf(data, "sample.pdf")
        assert "Real content" in text
        assert all(c.page_number == 2 for c in chunks if c.page_number)
    finally:
        os.unlink(pdf_path)


def test_extract_pdf_corrupted(tmp_env):
    with pytest.raises(Exception):
        extract_pdf(b"not a pdf", "bad.pdf")


def test_extract_pdf_scanned_detected(tmp_env):
    # A PDF with pages but no text = scanned
    doc = fitz.open()
    page = doc.new_page()
    # Insert an image-like drawing but no text
    page.draw_rect(fitz.Rect(50, 50, 100, 100))
    with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tf:
        pdf_path = tf.name
    doc.save(pdf_path)
    doc.close()
    try:
        with open(pdf_path, "rb") as f:
            data = f.read()
        with pytest.raises(Exception):
            extract_pdf(data, "scanned.pdf")
    finally:
        os.unlink(pdf_path)


# ---- DOCX extraction ----

def test_extract_docx_paragraphs(tmp_env):
    with tempfile.NamedTemporaryFile(suffix=".docx", delete=False) as tf:
        docx_path = tf.name
    try:
        make_docx(docx_path, ["Para one text.", "Para two text."])
        with open(docx_path, "rb") as f:
            data = f.read()
        text, chunks = extract_docx(data, "sample.docx")
        assert "Para one text." in text
        assert "Para two text." in text
        assert any("paragraph 1" in c.source_location for c in chunks)
        assert any("paragraph 2" in c.source_location for c in chunks)
    finally:
        os.unlink(docx_path)


def test_extract_docx_tables(tmp_env):
    with tempfile.NamedTemporaryFile(suffix=".docx", delete=False) as tf:
        docx_path = tf.name
    try:
        make_docx(
            docx_path,
            ["Intro."],
            tables=[[["Cell A1", "Cell A2"], ["Cell B1", "Cell B2"]]],
        )
        with open(docx_path, "rb") as f:
            data = f.read()
        text, chunks = extract_docx(data, "sample.docx")
        assert "Cell A1" in text
        assert "Cell B2" in text
        assert any("table 1" in c.source_location for c in chunks)
    finally:
        os.unlink(docx_path)


def test_extract_docx_invalid(tmp_env):
    with pytest.raises(Exception):
        extract_docx(b"not a docx", "bad.docx")


# ---- TXT extraction ----

def test_extract_txt_utf8(tmp_env):
    data = "Hello world\nLine two\nLine three".encode("utf-8")
    text, chunks = extract_txt(data, "sample.txt")
    assert "Hello world" in text
    assert "Line two" in text
    assert any("line 1" in c.source_location for c in chunks)
    assert any("line 2" in c.source_location for c in chunks)


def test_extract_txt_empty(tmp_env):
    with pytest.raises(Exception):
        extract_txt(b"", "empty.txt")


def test_extract_txt_decode_error(tmp_env):
    with pytest.raises(Exception):
        extract_txt(b"\xff\xfe invalid", "bad.txt")


# ---- Chunking ----

def test_chunk_creation(tmp_env):
    data = "A sentence here. Another sentence there. A third sentence over here.".encode("utf-8")
    text, chunks = extract_txt(data, "sample.txt")
    assert len(chunks) >= 1
    assert all(c.content for c in chunks)
    assert all(c.chunk_index is not None for c in chunks)


def test_chunk_ordering(tmp_env):
    data = ("Sentence one. " * 50 + "Sentence two. " * 50).encode("utf-8")
    text, chunks = extract_txt(data, "sample.txt")
    indices = [c.chunk_index for c in chunks]
    assert indices == sorted(indices)


def test_chunk_overlap(tmp_env):
    # Long text that forces multiple chunks with overlap
    long_text = ("word " * 300).encode("utf-8")
    text, chunks = extract_txt(long_text, "sample.txt")
    assert len(chunks) > 1
    # Overlap means consecutive chunks share some content words
    first = set(chunks[0].content.split())
    second = set(chunks[1].content.split())
    assert first & second, "Consecutive chunks should overlap"


# ---- Process upload / persistence ----

def test_process_upload_pdf_persistence(tmp_env):
    upload_dir, db_path = tmp_env
    with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tf:
        pdf_path = tf.name
    try:
        make_pdf(pdf_path, ["Page one text.", "Page two text."])
        with open(pdf_path, "rb") as f:
            data = f.read()
        result = process_upload(data, "sample.pdf", upload_dir=upload_dir, db_path=db_path)
        assert result.status == "processed"
        assert result.char_count > 0
        assert len(result.chunks) > 0

        docs = list_documents(db_path=db_path)
        assert len(docs) == 1
        assert docs[0]["original_name"] == "sample.pdf"
        assert docs[0]["file_type"] == "pdf"
        assert docs[0]["processing_status"] == "processed"
        assert docs[0]["char_count"] > 0
        assert docs[0]["chunk_count"] == len(result.chunks)

        # Stored file exists
        stored = Path(docs[0]["storage_path"])
        assert stored.exists()

        # Chunks persisted
        chunks = get_chunks(docs[0]["id"], db_path=db_path)
        assert len(chunks) == len(result.chunks)
        pages = {c["page_number"] for c in chunks if c["page_number"]}
        assert pages == {1, 2}
    finally:
        os.unlink(pdf_path)


def test_process_upload_duplicate_rejected(tmp_env):
    upload_dir, db_path = tmp_env
    data = b"unique content for duplicate test"
    process_upload(data, "first.txt", upload_dir=upload_dir, db_path=db_path)
    with pytest.raises(Exception):
        process_upload(data, "second.txt", upload_dir=upload_dir, db_path=db_path)


def test_process_upload_txt_persistence(tmp_env):
    upload_dir, db_path = tmp_env
    data = "Line one\nLine two\nLine three".encode("utf-8")
    result = process_upload(data, "notes.txt", upload_dir=upload_dir, db_path=db_path)
    docs = list_documents(db_path=db_path)
    assert len(docs) == 1
    assert docs[0]["original_name"] == "notes.txt"
    chunks = get_chunks(docs[0]["id"], db_path=db_path)
    assert len(chunks) >= 1


def test_delete_document_and_chunks(tmp_env):
    upload_dir, db_path = tmp_env
    data = "Content to delete".encode("utf-8")
    result = process_upload(data, "delete_me.txt", upload_dir=upload_dir, db_path=db_path)
    docs = list_documents(db_path=db_path)
    doc_id = docs[0]["id"]
    stored_path = Path(docs[0]["storage_path"])
    assert stored_path.exists()

    assert delete_document(doc_id, db_path=db_path, upload_dir=upload_dir) is True

    assert list_documents(db_path=db_path) == []
    assert get_chunks(doc_id, db_path=db_path) == []
    assert not stored_path.exists()


def test_delete_nonexistent_document(tmp_env):
    _, db_path = tmp_env
    assert delete_document(99999, db_path=db_path) is False


def test_storage_cleanup_on_failure(tmp_env):
    upload_dir, db_path = tmp_env
    # Corrupted PDF should not leave a stored file
    with pytest.raises(Exception):
        process_upload(b"not a pdf", "bad.pdf", upload_dir=upload_dir, db_path=db_path)
    assert list_documents(db_path=db_path) == []
    # No stray files in upload dir
    files = list(upload_dir.iterdir()) if upload_dir.exists() else []
    assert files == []


# ---- compute_sha256 ----

def test_compute_sha256_deterministic():
    h1 = compute_sha256(b"hello")
    h2 = compute_sha256(b"hello")
    assert h1 == h2
    assert len(h1) == 64


# ---- Import of UPLOAD_DIR constant ----

def test_upload_dir_constant():
    assert str(UPLOAD_DIR).endswith("data/uploads") or "uploads" in str(UPLOAD_DIR)
