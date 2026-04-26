"""
Example integration tests for API endpoints
"""
import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture
def client():
    """Create a test client for the FastAPI app.

    Uses ``with`` so o ``lifespan`` do FastAPI execute e ``init_db()`` crie as
    tabelas no banco efêmero do CI (onde não rodamos ``alembic upgrade``).
    """
    with TestClient(app) as test_client:
        yield test_client


class TestHealthEndpoint:
    """Test health check endpoint"""

    def test_health_check_returns_200(self, client):
        """Test that health endpoint returns 200"""
        response = client.get("/api/health")
        assert response.status_code == 200

    def test_health_check_has_status_field(self, client):
        """Test that health response has status field"""
        response = client.get("/api/health")
        data = response.json()
        assert "status" in data

    def test_root_endpoint(self, client):
        """Test root endpoint"""
        response = client.get("/")
        assert response.status_code == 200
        assert "message" in response.json()


class TestDocumentsEndpoint:
    """Test document endpoints"""

    def test_list_documents_returns_200(self, client):
        """Test that document list endpoint returns 200"""
        response = client.get("/api/documents")
        assert response.status_code == 200

    def test_list_documents_returns_list(self, client):
        """Test that document list endpoint returns a list"""
        response = client.get("/api/documents")
        data = response.json()
        assert isinstance(data, list)


class TestChatEndpoint:
    """Test chat endpoints"""

    def test_chat_requires_message(self, client):
        """Test that chat endpoint validates message"""
        response = client.post("/api/chat", json={})
        assert response.status_code == 422  # Validation error

    def test_chat_with_message(self, client):
        """Test chat endpoint with valid message"""
        response = client.post("/api/chat", json={"message": "Quais são os sintomas?"})
        assert response.status_code == 200
        data = response.json()
        assert "response" in data
        assert "conversation_id" in data
