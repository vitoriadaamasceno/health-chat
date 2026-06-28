"""Backend client for the Streamlit application."""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any, BinaryIO, Generator

import requests

from frontend_app.config import API_BASE


class FrontendApiError(Exception):
    """Raised when the backend returns an invalid or failed response."""


@dataclass(slots=True)
class ApiClient:
    """Thin HTTP client that isolates backend access from UI code."""

    api_base: str = API_BASE

    def send_chat_message(self, payload: dict[str, Any]) -> dict[str, Any]:
        return self._request_json("post", "/chat", json=payload, timeout=120)

    def stream_chat_message(
        self, payload: dict[str, Any]
    ) -> tuple[Generator[str, None, None], dict[str, Any]]:
        """Stream tokens from /chat/stream via SSE.

        Returns a ``(token_generator, metadata)`` tuple where *metadata* is a
        mutable dict populated with the final event payload once the generator
        is exhausted.
        """
        metadata: dict[str, Any] = {}

        def _gen() -> Generator[str, None, None]:
            try:
                with requests.post(
                    f"{self.api_base}/chat/stream",
                    json=payload,
                    stream=True,
                    timeout=120,
                ) as response:
                    response.raise_for_status()
                    for raw_line in response.iter_lines():
                        if not raw_line:
                            continue
                        line: str = (
                            raw_line.decode("utf-8") if isinstance(raw_line, bytes) else raw_line
                        )
                        if not line.startswith("data:"):
                            continue
                        data_str = line[len("data:"):].strip()
                        try:
                            event = json.loads(data_str)
                        except json.JSONDecodeError:
                            continue
                        if "token" in event:
                            yield event["token"] + " "
                        elif event.get("done"):
                            metadata.update(event)
            except requests.RequestException as exc:
                raise FrontendApiError(str(exc)) from exc

        return _gen(), metadata

    def list_documents(self) -> list[dict[str, Any]]:
        response = requests.get(f"{self.api_base}/documents", timeout=30)
        response.raise_for_status()
        data = response.json()
        return data if isinstance(data, list) else []

    def upload_document(
        self,
        file_name: str,
        file_handle: BinaryIO,
        content_type: str,
        description: str,
    ) -> dict[str, Any]:
        params = {"description": description} if description else {}
        files = {"file": (file_name, file_handle, content_type)}
        return self._request_json("post", "/documents/upload", files=files, params=params, timeout=120)

    def delete_document(self, document_id: str) -> dict[str, Any]:
        return self._request_json("delete", f"/documents/{document_id}", timeout=30)

    def get_runtime_llm_status(self) -> dict[str, Any]:
        """Resolve active LLM provider using backend healthcheck."""
        try:
            health = self._request_json("get", "/health", timeout=8)
        except (FrontendApiError, requests.RequestException):
            return {
                "primary_provider": "ollama",
                "openai_valid": False,
                "health_unavailable": True,
                "detected_llm": None,
            }

        llm_status = str(health.get("llm") or "").lower()
        if llm_status == "configured":
            return {
                "primary_provider": "openai",
                "openai_valid": True,
                "health_unavailable": False,
                "detected_llm": llm_status,
            }

        return {
            "primary_provider": "ollama",
            "openai_valid": False,
            "health_unavailable": False,
            "detected_llm": llm_status,
        }

    def _request_json(self, method: str, path: str, **kwargs: Any) -> dict[str, Any]:
        response = requests.request(method, f"{self.api_base}{path}", **kwargs)
        try:
            data = response.json()
        except ValueError:
            data = {}

        if not response.ok:
            detail = data.get("detail") or data.get("message") or "Erro desconhecido"
            raise FrontendApiError(str(detail))

        if not isinstance(data, dict):
            raise FrontendApiError("Resposta inválida do backend")
        return data
