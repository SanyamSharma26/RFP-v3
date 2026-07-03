"""RFPIndex — the single, read-only retrieval source shared by all agents.

The RFP is chunked and embedded exactly once (during ingestion). Only the
original RFP text is ever embedded — no agent output is indexed. The index is
held in memory (an ephemeral Chroma collection) for the duration of a job and
discarded on cleanup.
"""
from __future__ import annotations

import logging

import chromadb
from langchain_google_genai import GoogleGenerativeAIEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter

from app.core.config import settings
from app.core.retry import with_retries

logger = logging.getLogger(__name__)


class GeminiRFPEmbeddings(GoogleGenerativeAIEmbeddings):
    """Gemini embeddings that use the correct task_type per operation.

    ``retrieval_document`` when indexing RFP chunks, ``retrieval_query`` when
    embedding an agent's search query. task_type is forced via kwargs so this
    stays robust across langchain-google-genai signature changes.
    """

    def embed_documents(self, texts, *args, **kwargs):  # type: ignore[override]
        kwargs.setdefault("task_type", "retrieval_document")
        return super().embed_documents(texts, *args, **kwargs)

    def embed_query(self, text, *args, **kwargs):  # type: ignore[override]
        kwargs.setdefault("task_type", "retrieval_query")
        return super().embed_query(text, *args, **kwargs)


def _build_embeddings() -> GeminiRFPEmbeddings:
    return GeminiRFPEmbeddings(
        model=settings.EMBEDDING_MODEL,
        google_api_key=settings.GOOGLE_API_KEY,
    )


class RFPIndex:
    """In-memory vector index over a single RFP."""

    def __init__(self, client, collection, embeddings: GeminiRFPEmbeddings, name: str):
        self._client = client
        self._collection = collection
        self._embeddings = embeddings
        self._name = name

    # -- construction --------------------------------------------------------
    @classmethod
    def build(cls, text: str, job_id: str, step_cb=None) -> "RFPIndex":
        def _cb(action: str, result: str) -> None:
            if step_cb is not None:
                try:
                    step_cb(action, result)
                except Exception:  # noqa: BLE001
                    pass

        if not text or not text.strip():
            raise ValueError("Cannot index an empty RFP — no extractable text.")

        _cb("chunk_start",
            f"Splitting document into chunks "
            f"(size={settings.CHUNK_SIZE}, overlap={settings.CHUNK_OVERLAP}) …")
        splitter = RecursiveCharacterTextSplitter(
            chunk_size=settings.CHUNK_SIZE,
            chunk_overlap=settings.CHUNK_OVERLAP,
            separators=["\n\n", "\n", ". ", " ", ""],
        )
        chunks = [c for c in splitter.split_text(text) if c.strip()]
        if not chunks:
            raise ValueError("RFP produced no usable chunks after splitting.")
        _cb("chunk_done", f"Document split into {len(chunks)} searchable chunks")

        embeddings = _build_embeddings()
        _cb("embed_start",
            f"Sending {len(chunks)} chunks to Gemini embedding model "
            f"({settings.EMBEDDING_MODEL}) …")
        # Embed the whole document once (retrieval_document task type).
        vectors = with_retries(
            lambda: embeddings.embed_documents(chunks),
            label="embed RFP chunks",
        )
        _cb("embed_done",
            f"Received {len(vectors)} embedding vectors from Gemini")

        _cb("index_start", "Building in-memory vector index (ChromaDB) …")
        client = chromadb.EphemeralClient()
        name = f"rfp_{job_id}"
        collection = client.create_collection(name=name)
        collection.add(
            ids=[f"chunk-{i}" for i in range(len(chunks))],
            documents=chunks,
            embeddings=vectors,
            metadatas=[{"chunk": i} for i in range(len(chunks))],
        )
        _cb("index_done",
            f"Vector index ready — {len(chunks)} chunks are now searchable")
        logger.info("Built RFP index '%s' with %d chunks", name, len(chunks))
        return cls(client, collection, embeddings, name)

    # -- retrieval -----------------------------------------------------------
    def search(self, query: str, k: int = 5) -> str:
        """Return the top-k most relevant RFP passages as readable text."""
        qvec = with_retries(
            lambda: self._embeddings.embed_query(query),
            label="embed search query",
        )
        n = max(1, min(k, self._collection.count()))
        res = self._collection.query(query_embeddings=[qvec], n_results=n)
        docs = (res.get("documents") or [[]])[0]
        if not docs:
            return "No relevant passages found in the RFP for that query."
        parts = [f"[Passage {i + 1}]\n{doc.strip()}" for i, doc in enumerate(docs)]
        return "\n\n".join(parts)

    # -- teardown ------------------------------------------------------------
    def close(self) -> None:
        try:
            self._client.delete_collection(self._name)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Failed to delete collection %s: %s", self._name, exc)
