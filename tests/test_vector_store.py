"""
Tests for the VectorStore wrapper.
"""
from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

from core.models import DocumentChunk


class TestVectorStoreSearch:
    @patch("db.vector_store.chromadb")
    @patch("db.vector_store.OpenAIEmbeddings")
    def test_semantic_search_filters_by_threshold(self, mock_emb_cls, mock_chroma):
        from db.vector_store import VectorStore

        mock_collection = MagicMock()
        mock_collection.count.return_value = 10
        mock_collection.query.return_value = {
            "ids": [["chunk1", "chunk2"]],
            "documents": [["High relevance text", "Low relevance text"]],
            "metadatas": [[
                {"document_id": "doc1", "chunk_index": 0, "page_number": 1, "section": ""},
                {"document_id": "doc1", "chunk_index": 1, "page_number": 2, "section": ""},
            ]],
            "distances": [[0.1, 0.9]],  # 0.1 → similarity 0.9; 0.9 → similarity 0.1
        }
        mock_client = MagicMock()
        mock_client.get_or_create_collection.return_value = mock_collection
        mock_chroma.HttpClient.return_value = mock_client

        mock_embeddings = MagicMock()
        mock_embeddings.embed_documents.return_value = [[0.1] * 1536]
        mock_emb_cls.return_value = mock_embeddings

        vs = VectorStore()
        vs._client = mock_client
        vs._collection = mock_collection
        vs._embeddings = mock_embeddings

        results, elapsed_ms = vs.semantic_search(
            query="revenue risk", top_k=5, similarity_threshold=0.75
        )

        # Only chunk1 passes threshold (similarity 0.9 >= 0.75)
        assert len(results) == 1
        assert results[0].chunk_id == "chunk1"
        assert results[0].similarity_score >= 0.75
        assert elapsed_ms > 0

    @patch("db.vector_store.chromadb")
    @patch("db.vector_store.OpenAIEmbeddings")
    def test_upsert_chunks(self, mock_emb_cls, mock_chroma):
        from db.vector_store import VectorStore

        mock_collection = MagicMock()
        mock_client = MagicMock()
        mock_client.get_or_create_collection.return_value = mock_collection

        mock_embeddings = MagicMock()
        mock_embeddings.embed_documents.return_value = [[0.0] * 1536, [0.0] * 1536]
        mock_emb_cls.return_value = mock_embeddings

        vs = VectorStore()
        vs._client = mock_client
        vs._collection = mock_collection
        vs._embeddings = mock_embeddings

        chunks = [
            DocumentChunk(document_id="doc1", content="Revenue grew 15%", chunk_index=0),
            DocumentChunk(document_id="doc1", content="EBITDA margin expanded", chunk_index=1),
        ]

        count = vs.upsert_chunks(chunks)
        assert count == 2
        mock_collection.upsert.assert_called_once()

    def test_extract_highlights(self):
        from db.vector_store import VectorStore
        text = "The company reported strong revenue growth of 20% year over year in Q3."
        highlights = VectorStore._extract_highlights(text, "revenue growth")
        assert len(highlights) > 0
        assert any("revenue" in h.lower() or "growth" in h.lower() for h in highlights)

    def test_upsert_empty_chunks(self):
        from db.vector_store import VectorStore
        vs = VectorStore()
        vs._collection = MagicMock()
        vs._embeddings = MagicMock()
        result = vs.upsert_chunks([])
        assert result == 0
