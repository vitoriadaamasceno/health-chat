"""Cobertura de app.middleware.register_exception_handlers."""
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.middleware import register_exception_handlers
from app.utils.exceptions import DocumentProcessingError


@pytest.fixture
def app():
    app = FastAPI()
    register_exception_handlers(app)

    @app.get("/chatbot")
    async def _ce():
        raise DocumentProcessingError("oops")

    @app.get("/raw")
    async def _r():
        raise RuntimeError("boom")

    @app.post("/v")
    async def _v(item: dict):
        return item

    return app


def test_chatbot_exception_handler(app):
    client = TestClient(app, raise_server_exceptions=False)
    resp = client.get("/chatbot")
    assert resp.status_code == 400
    assert resp.json()["error"] == "DocumentProcessingError"


def test_validation_handler(app):
    client = TestClient(app, raise_server_exceptions=False)
    resp = client.post(
        "/v",
        content="not-json",
        headers={"content-type": "application/json"},
    )
    assert resp.status_code == 422


def test_general_exception_handler(app):
    client = TestClient(app, raise_server_exceptions=False)
    resp = client.get("/raw")
    assert resp.status_code == 500
    assert resp.json()["error"] == "InternalServerError"
