"""
FastAPI integration tests using TestClient.
"""
from __future__ import annotations

import io
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from api.main import app

client = TestClient(app)


class TestHealthEndpoints:
    def test_health_check(self):
        with patch("api.routers.health.get_vector_store") as mock_vs:
            mock_vs.return_value.collection_stats.return_value = {"total_chunks": 100}
            response = client.get("/api/v1/health")
        assert response.status_code == 200
        data = response.json()
        assert "status" in data
        assert "version" in data
        assert "uptime_seconds" in data

    def test_readiness(self):
        response = client.get("/api/v1/ready")
        assert response.status_code == 200
        assert response.json()["status"] == "ready"

    def test_liveness(self):
        response = client.get("/api/v1/live")
        assert response.status_code == 200
        assert response.json()["status"] == "alive"


class TestDocumentEndpoints:
    def test_upload_unsupported_format(self):
        response = client.post(
            "/api/v1/documents/upload",
            files={"file": ("test.exe", b"binary content", "application/octet-stream")},
        )
        assert response.status_code == 415

    def test_upload_valid_txt(self):
        with patch("api.routers.documents.get_pipeline") as mock_pipe:
            mock_pipeline = MagicMock()
            mock_pipeline.run.return_value = MagicMock(
                document_id="test-id",
                status=MagicMock(value="completed"),
                model_dump=lambda: {},
            )
            mock_pipe.return_value = mock_pipeline

            content = b"Revenue $500M. Net income $50M. Total assets $2B."
            response = client.post(
                "/api/v1/documents/upload",
                files={"file": ("report.txt", content, "text/plain")},
            )
        assert response.status_code == 202
        data = response.json()
        assert "document_id" in data
        assert data["status"] == "pending"

    def test_get_nonexistent_document_status(self):
        response = client.get("/api/v1/documents/nonexistent-id/status")
        assert response.status_code == 404

    def test_list_documents(self):
        response = client.get("/api/v1/documents/")
        assert response.status_code == 200
        data = response.json()
        assert "total" in data
        assert "items" in data

    def test_delete_nonexistent_document(self):
        response = client.delete("/api/v1/documents/nonexistent-id")
        assert response.status_code == 404


class TestSearchEndpoints:
    def test_search_empty_query(self):
        response = client.post(
            "/api/v1/search/",
            json={"query": "  ", "top_k": 5},
        )
        assert response.status_code == 400

    def test_search_valid_query(self):
        with patch("api.routers.search.get_vector_store") as mock_vs:
            mock_vs.return_value.semantic_search.return_value = ([], 12.5)
            response = client.post(
                "/api/v1/search/",
                json={"query": "revenue growth risk factors", "top_k": 5},
            )
        assert response.status_code == 200
        data = response.json()
        assert "results" in data
        assert "search_time_ms" in data
        assert data["query"] == "revenue growth risk factors"

    def test_search_suggestions(self):
        response = client.get("/api/v1/search/suggest")
        assert response.status_code == 200
        data = response.json()
        assert "suggestions" in data
        assert len(data["suggestions"]) > 0


class TestAnalyticsEndpoints:
    def test_analytics_summary(self):
        response = client.get("/api/v1/analytics/summary")
        assert response.status_code == 200
        data = response.json()
        assert "total_documents" in data
        assert "avg_risk_score" in data

    def test_risk_distribution(self):
        response = client.get("/api/v1/analytics/risk-distribution")
        assert response.status_code == 200
        data = response.json()
        assert "distribution" in data
        assert "total" in data


class TestAuthEndpoints:
    def test_login_valid(self):
        response = client.post(
            "/api/v1/auth/token",
            data={"username": "admin@example.com", "password": "adminpassword"},
        )
        assert response.status_code == 200
        data = response.json()
        assert "access_token" in data
        assert data["token_type"] == "bearer"

    def test_login_invalid(self):
        response = client.post(
            "/api/v1/auth/token",
            data={"username": "admin@example.com", "password": "wrongpassword"},
        )
        assert response.status_code == 401

    def test_register_new_user(self):
        response = client.post(
            "/api/v1/auth/register",
            json={
                "email": "newuser@example.com",
                "password": "securepassword123",
                "full_name": "New User",
            },
        )
        assert response.status_code == 201
        data = response.json()
        assert data["email"] == "newuser@example.com"

    def test_register_duplicate_email(self):
        client.post(
            "/api/v1/auth/register",
            json={
                "email": "dup@example.com",
                "password": "password123",
                "full_name": "First User",
            },
        )
        response = client.post(
            "/api/v1/auth/register",
            json={
                "email": "dup@example.com",
                "password": "password123",
                "full_name": "Second User",
            },
        )
        assert response.status_code == 409
