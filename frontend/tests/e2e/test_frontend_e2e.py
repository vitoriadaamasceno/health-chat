"""E2E smoke test do frontend Streamlit contra stack Docker viva.

Este teste e opt-in localmente: execute com RUN_FRONTEND_E2E=1.
No CI, o workflow define a variavel para sempre validar o fluxo.
"""
from __future__ import annotations

import os
import time

import pytest
import requests


RUN_FRONTEND_E2E = os.environ.get("RUN_FRONTEND_E2E", "0") == "1"
FRONTEND_URL = os.environ.get("FRONTEND_URL", "http://localhost:8501").rstrip("/")
BACKEND_URL = os.environ.get("BACKEND_URL", "http://localhost:8000").rstrip("/")


pytestmark = pytest.mark.skipif(
    not RUN_FRONTEND_E2E,
    reason="Defina RUN_FRONTEND_E2E=1 para executar o E2E de frontend.",
)


def _wait_healthy(url: str, timeout_s: int = 60) -> None:
    deadline = time.time() + timeout_s
    last_error: str | None = None
    while time.time() < deadline:
        try:
            response = requests.get(url, timeout=5)
            if response.ok:
                return
            last_error = f"status={response.status_code}"
        except requests.RequestException as exc:
            last_error = str(exc)
        time.sleep(2)
    raise AssertionError(f"Servico nao ficou saudavel em {url}. Ultimo erro: {last_error}")


def test_frontend_and_backend_are_reachable() -> None:
    _wait_healthy(f"{FRONTEND_URL}/_stcore/health", timeout_s=90)
    _wait_healthy(f"{BACKEND_URL}/api/health", timeout_s=90)


def test_frontend_root_renders_html() -> None:
    response = requests.get(FRONTEND_URL, timeout=10)
    assert response.status_code == 200
    body = response.text.lower()
    assert "streamlit" in body or "chatbot" in body
