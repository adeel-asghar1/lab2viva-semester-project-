"""Tests for Lab2Viva Stage 2 RAG service."""

import os
import tempfile
from unittest.mock import MagicMock, patch

import chromadb
import pytest
from fastembed import TextEmbedding

from lab2viva.database import DB_PATH, get_connection
from lab2viva.services.rag_service import (
    COLLECTION_NAME,
    EMBEDDING_DIM,
    EMBEDDING_MODEL,
    RAGService,
)


@pytest.fixture
def tmp_env(tmp_path):
    """Provide a temporary ChromaDB dir and temp SQLite db path."""
    chroma_dir = tmp_path / "chroma"
    db_path = tmp_path / "test.db"
    yield chroma_dir, db_path


@pytest.fixture
def fake_embeddings():
    """Deterministic fake embeddings for testing."""
    return [
        [0.1] * EMBEDDING_DIM,
        [0.2] * EMBEDDING_DIM,
        [0.3] * EMBEDDING_DIM,
    ]


# ---- ChromaDB initialization ----

def test_chromadb_initialization(tmp_env):
    chroma_dir, db_path = tmp_env
    rag = RAGService(db_path=str(db_path), chroma_path=str(chroma_dir))
    rag.initialize_vector_store()
    assert chroma_dir.exists()


def test_collection_creation(tmp_env):
    chroma_dir, db_path = tmp_env
    rag = RAGService(db_path=str(db_path), chroma_path=str(chroma_dir))
    collection = rag._get_collection()
    assert collection.name == COLLECTION_NAME


def test_collection_persistence_across_instances(tmp_env):
    chroma_dir, db_path = tmp_env
    rag1 = RAGService(db_path=str(db_path), chroma_path=str(chroma_dir))
    rag1.initialize_vector_store()
    # Second instance should see the same collection
    rag2 = RAGService(db_path=str(db_path), chroma_path=str(chroma_dir))
    collection = rag2._get_collection()
    assert collection.name == COLLECTION_NAME


# ---- Setup helper: create a document and chunks in SQLite ----

def _create_doc_with_chunks(db_path, num_chunks=3):
    """Create a document and chunks in SQLite, return document_id."""
    from lab2viva.database import init_db
    init_db(str(db_path))
    conn = get_connection(str(db_path))
    try:
        conn.execute(
            """
            INSERT INTO documents
                (filename, original_name, file_type, content_hash,
                 storage_path, processing_status, char_count)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            ("doc.txt", "doc.txt", "txt", "abc123", "/tmp/doc.txt", "processed", 100),
        )
        doc_id = conn.execute("SELECT last_insert_rowid()").fetchone()[0]
        for i in range(num_chunks):
            conn.execute(
                """
                INSERT INTO document_chunks
                    (document_id, chunk_index, content, page_number, source_location)
                VALUES (?, ?, ?, ?, ?)
                """,
                (doc_id, i, f"Chunk {i} content about testing.", None, f"line {i + 1}"),
            )
        conn.commit()
        return doc_id
    finally:
        conn.close()


# ---- Indexing ----

@patch.object(TextEmbedding, "embed")
def test_index_document(mock_embed, tmp_env, fake_embeddings):
    chroma_dir, db_path = tmp_env
    mock_embed.return_value = fake_embeddings[:3]
    doc_id = _create_doc_with_chunks(db_path, num_chunks=3)
    rag = RAGService(db_path=str(db_path), chroma_path=str(chroma_dir))
    count = rag.index_document(doc_id)
    assert count == 3
    # Verify collection has vectors
    collection = rag._get_collection()
    assert collection.count() == 3


@patch.object(TextEmbedding, "embed")
def test_reindex_without_duplicates(mock_embed, tmp_env, fake_embeddings):
    chroma_dir, db_path = tmp_env
    mock_embed.return_value = fake_embeddings[:3]
    doc_id = _create_doc_with_chunks(db_path, num_chunks=3)
    rag = RAGService(db_path=str(db_path), chroma_path=str(chroma_dir))
    rag.index_document(doc_id)
    assert rag._get_collection().count() == 3
    # Re-index same document
    rag.index_document(doc_id)
    assert rag._get_collection().count() == 3  # no duplicates


@patch.object(TextEmbedding, "embed")
def test_delete_document_index(mock_embed, tmp_env, fake_embeddings):
    chroma_dir, db_path = tmp_env
    mock_embed.return_value = fake_embeddings[:3]
    doc_id = _create_doc_with_chunks(db_path, num_chunks=3)
    rag = RAGService(db_path=str(db_path), chroma_path=str(chroma_dir))
    rag.index_document(doc_id)
    assert rag._get_collection().count() == 3
    result = rag.delete_document_index(doc_id)
    assert result is True
    assert rag._get_collection().count() == 0


# ---- Embeddings ----

@patch.object(TextEmbedding, "embed")
def test_chunk_embedding_workflow(mock_embed, tmp_env, fake_embeddings):
    chroma_dir, db_path = tmp_env
    mock_embed.return_value = fake_embeddings
    rag = RAGService(db_path=str(db_path), chroma_path=str(chroma_dir))
    vectors = rag.embed_texts(["text one", "text two", "text three"])
    assert len(vectors) == 3
    assert all(len(v) == EMBEDDING_DIM for v in vectors)


@patch.object(TextEmbedding, "embed")
def test_query_embedding_workflow(mock_embed, tmp_env, fake_embeddings):
    chroma_dir, db_path = tmp_env
    mock_embed.return_value = [fake_embeddings[0]]
    rag = RAGService(db_path=str(db_path), chroma_path=str(chroma_dir))
    vector = rag.embed_query("test question")
    assert len(vector) == EMBEDDING_DIM


@patch.object(TextEmbedding, "embed", side_effect=Exception("model download failed"))
def test_embedding_error(mock_embed, tmp_env):
    chroma_dir, db_path = tmp_env
    rag = RAGService(db_path=str(db_path), chroma_path=str(chroma_dir))
    from lab2viva.services.rag_service import EmbeddingError
    with pytest.raises(EmbeddingError):
        rag.embed_texts(["test"])


# ---- Retrieval ----

@patch.object(TextEmbedding, "embed")
def test_relevant_chunk_retrieval(mock_embed, tmp_env, fake_embeddings):
    chroma_dir, db_path = tmp_env
    mock_embed.return_value = fake_embeddings[:3]
    doc_id = _create_doc_with_chunks(db_path, num_chunks=3)
    rag = RAGService(db_path=str(db_path), chroma_path=str(chroma_dir))
    rag.index_document(doc_id)
    results = rag.search_documents("testing", top_k=2)
    assert len(results) <= 2
    for r in results:
        assert "content" in r
        assert "document_id" in r
        assert "distance" in r


@patch.object(TextEmbedding, "embed")
def test_retrieval_metadata_preservation(mock_embed, tmp_env, fake_embeddings):
    chroma_dir, db_path = tmp_env
    mock_embed.return_value = fake_embeddings[:3]
    doc_id = _create_doc_with_chunks(db_path, num_chunks=3)
    rag = RAGService(db_path=str(db_path), chroma_path=str(chroma_dir))
    rag.index_document(doc_id)
    results = rag.search_documents("testing", top_k=3)
    assert len(results) > 0
    for r in results:
        assert r["filename"] is not None
        assert "source_location" in r


@patch.object(TextEmbedding, "embed")
def test_top_k_behavior(mock_embed, tmp_env, fake_embeddings):
    chroma_dir, db_path = tmp_env
    mock_embed.return_value = fake_embeddings[:3]
    doc_id = _create_doc_with_chunks(db_path, num_chunks=3)
    rag = RAGService(db_path=str(db_path), chroma_path=str(chroma_dir))
    rag.index_document(doc_id)
    results = rag.search_documents("testing", top_k=2)
    assert len(results) == 2


@patch.object(TextEmbedding, "embed")
def test_empty_collection(mock_embed, tmp_env, fake_embeddings):
    chroma_dir, db_path = tmp_env
    mock_embed.return_value = [fake_embeddings[0]]
    rag = RAGService(db_path=str(db_path), chroma_path=str(chroma_dir))
    rag.initialize_vector_store()
    results = rag.search_documents("anything", top_k=4)
    assert results == []


def test_invalid_question(tmp_env):
    chroma_dir, db_path = tmp_env
    rag = RAGService(db_path=str(db_path), chroma_path=str(chroma_dir))
    rag.initialize_vector_store()
    from lab2viva.services.rag_service import RAGError
    with pytest.raises(RAGError):
        rag.search_documents("", top_k=4)


@patch.object(TextEmbedding, "embed")
def test_no_indexed_documents(mock_embed, tmp_env, fake_embeddings):
    chroma_dir, db_path = tmp_env
    mock_embed.return_value = [fake_embeddings[0]]
    rag = RAGService(db_path=str(db_path), chroma_path=str(chroma_dir))
    # Create a doc but don't index it
    _create_doc_with_chunks(db_path, num_chunks=1)
    results = rag.search_documents("testing", top_k=4)
    assert results == []


# ---- Index status ----

def test_get_index_status(tmp_env):
    chroma_dir, db_path = tmp_env
    from lab2viva.database import init_db
    init_db(str(db_path))
    rag = RAGService(db_path=str(db_path), chroma_path=str(chroma_dir))
    rag.initialize_vector_store()
    status = rag.get_index_status()
    assert "vector_count" in status
    assert "document_count" in status
    assert "indexed" in status
    assert "pending" in status
    assert "failed" in status


# ---- Constants ----

def test_embedding_constants():
    assert EMBEDDING_MODEL == "BAAI/bge-small-en-v1.5"
    assert EMBEDDING_DIM == 384


# ---- Chat history ----

def test_chat_message_persistence(tmp_env):
    chroma_dir, db_path = tmp_env
    from lab2viva.database import init_db
    init_db(str(db_path))
    conn = get_connection(str(db_path))
    try:
        conn.execute(
            "INSERT INTO chat_messages (conversation_id, role, content) VALUES (?, ?, ?)",
            ("conv-1", "user", "Hello"),
        )
        conn.execute(
            "INSERT INTO chat_messages (conversation_id, role, content) VALUES (?, ?, ?)",
            ("conv-1", "assistant", "Hi there"),
        )
        conn.commit()
        rows = conn.execute(
            "SELECT role, content FROM chat_messages WHERE conversation_id = ? ORDER BY created_at ASC",
            ("conv-1",),
        ).fetchall()
        assert len(rows) == 2
        assert rows[0]["role"] == "user"
        assert rows[0]["content"] == "Hello"
        assert rows[1]["role"] == "assistant"
        assert rows[1]["content"] == "Hi there"
    finally:
        conn.close()


def test_chat_message_ordering(tmp_env):
    chroma_dir, db_path = tmp_env
    from lab2viva.database import init_db
    init_db(str(db_path))
    conn = get_connection(str(db_path))
    try:
        for i in range(5):
            conn.execute(
                "INSERT INTO chat_messages (conversation_id, role, content) VALUES (?, ?, ?)",
                ("conv-1", "user", f"msg {i}"),
            )
        conn.commit()
        rows = conn.execute(
            "SELECT content FROM chat_messages WHERE conversation_id = ? ORDER BY created_at ASC",
            ("conv-1",),
        ).fetchall()
        contents = [r["content"] for r in rows]
        assert contents == ["msg 0", "msg 1", "msg 2", "msg 3", "msg 4"]
    finally:
        conn.close()


def test_chat_conversation_isolation(tmp_env):
    chroma_dir, db_path = tmp_env
    from lab2viva.database import init_db
    init_db(str(db_path))
    conn = get_connection(str(db_path))
    try:
        conn.execute(
            "INSERT INTO chat_messages (conversation_id, role, content) VALUES (?, ?, ?)",
            ("conv-a", "user", "message A"),
        )
        conn.execute(
            "INSERT INTO chat_messages (conversation_id, role, content) VALUES (?, ?, ?)",
            ("conv-b", "user", "message B"),
        )
        conn.commit()
        rows_a = conn.execute(
            "SELECT content FROM chat_messages WHERE conversation_id = ?",
            ("conv-a",),
        ).fetchall()
        rows_b = conn.execute(
            "SELECT content FROM chat_messages WHERE conversation_id = ?",
            ("conv-b",),
        ).fetchall()
        assert len(rows_a) == 1
        assert rows_a[0]["content"] == "message A"
        assert len(rows_b) == 1
        assert rows_b[0]["content"] == "message B"
    finally:
        conn.close()


def test_clear_conversation(tmp_env):
    chroma_dir, db_path = tmp_env
    from lab2viva.database import init_db
    init_db(str(db_path))
    conn = get_connection(str(db_path))
    try:
        conn.execute(
            "INSERT INTO chat_messages (conversation_id, role, content) VALUES (?, ?, ?)",
            ("conv-1", "user", "to be deleted"),
        )
        conn.commit()
        assert conn.execute("SELECT count(*) FROM chat_messages").fetchone()[0] == 1
        conn.execute("DELETE FROM chat_messages")
        conn.commit()
        assert conn.execute("SELECT count(*) FROM chat_messages").fetchone()[0] == 0
    finally:
        conn.close()

