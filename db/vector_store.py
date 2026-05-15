"""ChromaDB vector store client with semantic search."""
from __future__ import annotations
import time
from typing import Any, Dict, List, Optional, Tuple
from core.config import settings
from core.models import DocumentChunk, SearchResult

class VectorStore:
    """ChromaDB-backed vector store with OpenAI embeddings."""

    def __init__(self):
        self._client = None
        self._collection = None
        self._embeddings = None

    def initialize(self):
        import chromadb
        from chromadb.config import Settings as CS
        try:
            self._client = chromadb.HttpClient(
                host=settings.CHROMA_HOST, port=settings.CHROMA_PORT,
                settings=CS(anonymized_telemetry=False))
        except Exception:
            self._client = chromadb.Client()
        self._collection = self._client.get_or_create_collection(
            name=settings.CHROMA_COLLECTION_NAME,
            metadata={"hnsw:space": "cosine"})
        try:
            from langchain_openai import OpenAIEmbeddings
            self._embeddings = OpenAIEmbeddings(
                model=settings.OPENAI_EMBEDDING_MODEL,
                openai_api_key=settings.OPENAI_API_KEY)
        except Exception:
            self._embeddings = None

    def close(self): pass

    def _embed(self, texts: List[str]) -> List[List[float]]:
        if self._embeddings:
            try:
                return self._embeddings.embed_documents(texts)
            except Exception:
                pass
        return [[0.0] * 1536 for _ in texts]

    def upsert_chunks(self, chunks: List[DocumentChunk]) -> int:
        if not chunks:
            return 0
        texts = [c.content for c in chunks]
        ids = [c.chunk_id for c in chunks]
        embeddings = self._embed(texts)
        metadatas = [
            {"document_id": c.document_id, "chunk_index": c.chunk_index,
             "page_number": c.page_number or -1, "section": c.section or ""}
            for c in chunks]
        for chunk, emb in zip(chunks, embeddings):
            chunk.embedding = emb
        self._collection.upsert(ids=ids, documents=texts,
                                 embeddings=embeddings, metadatas=metadatas)
        return len(chunks)

    def delete_document(self, document_id: str):
        self._collection.delete(where={"document_id": document_id})

    def semantic_search(self, query: str, top_k: int = 5,
                        document_ids=None, similarity_threshold: float = 0.75,
                        filters=None) -> Tuple[List[SearchResult], float]:
        t0 = time.perf_counter()
        qe = self._embed([query])[0]
        where = {}
        if document_ids:
            where["document_id"] = {"$in": document_ids}
        if filters:
            where.update(filters)
        raw = self._collection.query(
            query_embeddings=[qe], n_results=top_k,
            where=where if where else None,
            include=["documents", "metadatas", "distances"])
        results = []
        for doc, meta, dist, cid in zip(
            raw.get("documents", [[]])[0],
            raw.get("metadatas", [[]])[0],
            raw.get("distances", [[]])[0],
            raw.get("ids", [[]])[0]):
            sim = 1.0 - dist
            if sim < similarity_threshold:
                continue
            results.append(SearchResult(
                chunk_id=cid, document_id=meta.get("document_id", ""),
                content=doc, similarity_score=round(sim, 4),
                metadata=meta,
                highlights=self._highlights(doc, query)))
        return results, (time.perf_counter() - t0) * 1000

    @staticmethod
    def _highlights(text: str, query: str, window: int = 100) -> List[str]:
        hl, tl = [], text.lower()
        for term in query.lower().split():
            i = tl.find(term)
            if i != -1:
                s = text[max(0, i - window//2): min(len(text), i + window//2)].strip()
                if s and s not in hl:
                    hl.append(f"…{s}…")
        return hl[:3]

    def collection_stats(self) -> Dict[str, Any]:
        return {"collection_name": settings.CHROMA_COLLECTION_NAME,
                "total_chunks": self._collection.count(),
                "embedding_model": settings.OPENAI_EMBEDDING_MODEL}

_vs: Optional[VectorStore] = None

def get_vector_store() -> VectorStore:
    global _vs
    if _vs is None:
        _vs = VectorStore()
        _vs.initialize()
    return _vs
