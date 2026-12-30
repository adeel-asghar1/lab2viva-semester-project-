"""RAG service for Lab2Viva — vector indexing and semantic retrieval."""

from pathlib import Path
from typing import Optional

import chromadb

from lab2viva.config import get_rag_settings
from lab2viva.database import DB_PATH, get_connection

CHROMA_DIR = Path("data") / "chroma"
COLLECTION_NAME = "lab2viva_documents"
EMBEDDING_MODEL = "BAAI/bge-small-en-v1.5"
EMBEDDING_DIM = 384


class RAGError(Exception):
    """Base exception for RAG service errors."""


class EmbeddingError(RAGError):
    """Raised when embedding generation fails."""


class RAGService:
    """Vector indexing and semantic retrieval using ChromaDB + FastEmbed."""

    def __init__(
        self,
        db_path: str = DB_PATH,
        chroma_path: Path | str = CHROMA_DIR,
    ) -> None:
        self.db_path = db_path
        self.chroma_path = Path(chroma_path)
        self._client: Optional[chromadb.PersistentClient] = None
        self._collection = None
        self._embedder = None

    # ------------------------------------------------------------------
    # ChromaDB access
    # ------------------------------------------------------------------
    def _get_client(self) -> chromadb.PersistentClient:
        if self._client is None:
            self.chroma_path.mkdir(parents=True, exist_ok=True)
            self._client = chromadb.PersistentClient(path=str(self.chroma_path))
        return self._client

    def _get_collection(self):
        if self._collection is None:
            client = self._get_client()
            try:
                self._collection = client.get_collection(name=COLLECTION_NAME)
            except Exception:
                self._collection = client.create_collection(
                    name=COLLECTION_NAME,
                    metadata={"hnsw:space": "cosine"},
                )
        return self._collection

    # ------------------------------------------------------------------
    # Embedding model (lazy, cached)
    # ------------------------------------------------------------------
    def _get_embedder(self):
        if self._embedder is None:
            from fastembed import TextEmbedding

            self._embedder = TextEmbedding(model_name=EMBEDDING_MODEL)
        return self._embedder

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        """Generate embeddings for a list of texts."""
        try:
            embedder = self._get_embedder()
            vectors = list(embedder.embed(texts))
            result: list[list[float]] = []
            for v in vectors:
                if hasattr(v, "tolist"):
                    result.append(v.tolist())
                else:
                    result.append(list(v))
            return result
        except Exception as exc:
            raise EmbeddingError(f"Embedding generation failed: {exc}") from exc

    def embed_query(self, query: str) -> list[float]:
        """Generate an embedding for a single query string."""
        vectors = self.embed_texts([query])
        return vectors[0]

    # ------------------------------------------------------------------
    # SQLite chunk access
    # ------------------------------------------------------------------
    def _get_document_chunks(self, document_id: int) -> list[dict]:
        conn = get_connection(self.db_path)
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

    def _get_all_documents(self) -> list[dict]:
        conn = get_connection(self.db_path)
        try:
            rows = conn.execute(
                """
                SELECT d.id, d.original_name, d.file_type,
                       d.indexing_status, d.indexed_chunks
                FROM documents d
                ORDER BY d.uploaded_at DESC
                """
            ).fetchall()
            return [dict(row) for row in rows]
        finally:
            conn.close()

    def _update_index_status(
        self,
        document_id: int,
        status: str,
        chunk_count: int,
    ) -> None:
        conn = get_connection(self.db_path)
        try:
            from datetime import datetime, timezone

            now = datetime.now(timezone.utc).isoformat()
            conn.execute(
                """
                UPDATE documents
                SET indexing_status = ?, indexed_chunks = ?, indexed_at = ?
                WHERE id = ?
                """,
                (status, chunk_count, now, document_id),
            )
            conn.commit()
        finally:
            conn.close()

    # ------------------------------------------------------------------
    # Indexing operations
    # ------------------------------------------------------------------
    def initialize_vector_store(self) -> None:
        """Ensure the ChromaDB collection exists."""
        self._get_collection()

    def index_document(self, document_id: int) -> int:
        """Index a single document's chunks into ChromaDB.

        Returns the number of chunks indexed.
        """
        chunks = self._get_document_chunks(document_id)
        if not chunks:
            self._update_index_status(document_id, "indexed", 0)
            return 0

        texts = [c["content"] for c in chunks]
        try:
            vectors = self.embed_texts(texts)
        except EmbeddingError:
            self._update_index_status(document_id, "failed", 0)
            raise

        collection = self._get_collection()
        ids = [f"chunk_{c['id']}" for c in chunks]
        metadatas = [
            {
                "document_id": str(c["id"]),
                "chunk_index": c["chunk_index"],
                "page_number": c["page_number"] if c["page_number"] is not None else -1,
                "source_location": c["source_location"] or "",
            }
            for c in chunks
        ]

        # Upsert: delete existing vectors for this document first, then add.
        try:
            existing_chunks = self._get_document_chunks(document_id)
            existing_ids = [f"chunk_{c['id']}" for c in existing_chunks]
            if existing_ids:
                collection.delete(ids=existing_ids)
        except Exception:
            pass

        collection.add(
            ids=ids,
            embeddings=vectors,
            documents=texts,
            metadatas=metadatas,
        )

        self._update_index_status(document_id, "indexed", len(chunks))
        return len(chunks)

    def index_all_documents(self) -> dict[str, int]:
        """Index all documents that are not already indexed.

        Returns a dict mapping document_id -> number of chunks indexed.
        """
        docs = self._get_all_documents()
        results: dict[str, int] = {}
        for doc in docs:
            doc_id = doc["id"]
            # Re-index if not indexed, or if chunk count changed.
            current_chunks = len(self._get_document_chunks(doc_id))
            if (
                doc["indexing_status"] == "indexed"
                and doc["indexed_chunks"] == current_chunks
                and current_chunks > 0
            ):
                results[str(doc_id)] = 0  # already up to date
                continue
            try:
                count = self.index_document(doc_id)
                results[str(doc_id)] = count
            except Exception:
                results[str(doc_id)] = -1  # failed
        return results

    def delete_document_index(self, document_id: int) -> bool:
        """Remove all vectors for a document from ChromaDB."""
        collection = self._get_collection()
        try:
            # Look up chunk IDs from SQLite to compute exact vector IDs.
            chunks = self._get_document_chunks(document_id)
            vector_ids = [f"chunk_{c['id']}" for c in chunks]
            if vector_ids:
                collection.delete(ids=vector_ids)
        except Exception:
            return False
        self._update_index_status(document_id, "pending", 0)
        return True

    # ------------------------------------------------------------------
    # Retrieval
    # ------------------------------------------------------------------
    def search_documents(
        self,
        query: str,
        top_k: int = 4,
    ) -> list[dict]:
        """Semantically search indexed document chunks.

        Returns a list of results with metadata and distance.
        """
        if not query or not query.strip():
            raise RAGError("Search query cannot be empty.")

        collection = self._get_collection()
        count = collection.count()
        if count == 0:
            return []

        query_vector = self.embed_query(query.strip())

        results = collection.query(
            query_embeddings=[query_vector],
            n_results=min(top_k, count),
            include=["documents", "metadatas", "distances"],
        )

        retrieved: list[dict] = []
        ids_list = results.get("ids", [[]])[0]
        docs_list = results.get("documents", [[]])[0]
        metas_list = results.get("metadatas", [[]])[0]
        distances_list = results.get("distances", [[]])[0]

        # Look up filenames for the retrieved documents.
        doc_ids = [
            m.get("document_id") for m in metas_list if m.get("document_id") is not None
        ]
        filename_map = self._get_filenames(doc_ids)

        for i, chunk_id in enumerate(ids_list):
            meta = metas_list[i] if i < len(metas_list) else {}
            doc_id = meta.get("document_id")
            retrieved.append(
                {
                    "vector_id": chunk_id,
                    "content": docs_list[i] if i < len(docs_list) else "",
                    "document_id": doc_id,
                    "filename": filename_map.get(doc_id, "unknown document"),
                    "chunk_index": meta.get("chunk_index"),
                    "page_number": meta.get("page_number"),
                    "source_location": meta.get("source_location", ""),
                    "distance": distances_list[i] if i < len(distances_list) else None,
                }
            )

        return retrieved

    def _get_filenames(self, doc_ids: list) -> dict[str, str]:
        """Look up original filenames for a list of document IDs."""
        if not doc_ids:
            return {}
        int_ids = []
        for did in doc_ids:
            try:
                int_ids.append(int(did))
            except (ValueError, TypeError):
                pass
        if not int_ids:
            return {}
        conn = get_connection(self.db_path)
        try:
            placeholders = ",".join("?" for _ in int_ids)
            rows = conn.execute(
                f"""
                SELECT id, original_name FROM documents
                WHERE id IN ({placeholders})
                """,
                int_ids,
            ).fetchall()
            return {str(row["id"]): row["original_name"] for row in rows}
        finally:
            conn.close()

    def get_index_status(self) -> dict:
        """Return overall indexing status."""
        collection = self._get_collection()
        try:
            vector_count = collection.count()
        except Exception:
            vector_count = 0

        docs = self._get_all_documents()
        indexed = 0
        pending = 0
        failed = 0
        total_chunks = 0

        for doc in docs:
            status = doc["indexing_status"]
            if status == "indexed":
                indexed += 1
                total_chunks += doc["indexed_chunks"] or 0
            elif status == "failed":
                failed += 1
            else:
                pending += 1

        return {
            "vector_count": vector_count,
            "document_count": len(docs),
            "indexed": indexed,
            "pending": pending,
            "failed": failed,
            "total_indexed_chunks": total_chunks,
        }
