"""
Health check endpoints with dependency validation
"""
import logging
import time
from datetime import datetime
from typing import Any, Dict, Tuple

import requests
from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.config import settings
from app.dependencies import get_db
from app.models.schemas import HealthCheck

logger = logging.getLogger(__name__)
router = APIRouter()
_OPENAI_HEALTH_CACHE_TTL_SECONDS = 60.0
_openai_health_cache: dict[str, Any] = {"checked_at": 0.0, "ok": False}


def _is_openai_available() -> bool:
    """Validate OpenAI API key with short timeout and short-lived cache."""
    now = time.time()
    checked_at = float(_openai_health_cache.get("checked_at", 0.0))
    if now - checked_at < _OPENAI_HEALTH_CACHE_TTL_SECONDS:
        return bool(_openai_health_cache.get("ok", False))

    headers = {"Authorization": f"Bearer {settings.openai_api_key}"}
    try:
        response = requests.get(
            "https://api.openai.com/v1/models",
            headers=headers,
            timeout=1.5,
        )
        ok = response.status_code == 200
        if not ok:
            logger.warning(
                "OpenAI health check failed with status %s. Falling back to Ollama.",
                response.status_code,
            )
    except requests.RequestException as exc:
        logger.warning("OpenAI health check request failed. Falling back to Ollama: %s", exc)
        ok = False

    _openai_health_cache["checked_at"] = now
    _openai_health_cache["ok"] = ok
    return ok


async def check_database(db: Session) -> Tuple[str, Dict[str, Any]]:
    """Check PostgreSQL connectivity"""
    try:
        # Execute a simple query
        db.execute(text("SELECT 1"))
        return "connected", {"type": "PostgreSQL"}
    except Exception as e:
        logger.error(f"Database health check failed: {e}")
        return "failed", {"error": str(e)}


async def check_chromadb() -> Tuple[str, Dict[str, Any]]:
    """Check ChromaDB connectivity"""
    try:
        url = f"http://{settings.chromadb_host}:{settings.chromadb_port}/api/v2/heartbeat"
        response = requests.get(url, timeout=2)
        if response.status_code == 200:
            return "connected", {"heartbeat": "ok"}
        return "unreachable", {"code": response.status_code}
    except requests.exceptions.Timeout:
        logger.error("ChromaDB health check timeout")
        return "timeout", {
            "host": settings.chromadb_host,
            "port": settings.chromadb_port,
        }
    except Exception as e:
        logger.error(f"ChromaDB health check failed: {e}")
        return "failed", {"error": str(e)}


async def check_llm() -> Tuple[str, Dict[str, Any]]:
    """Check LLM availability (OpenAI or Ollama)"""
    try:
        openai_available = bool(settings.openai_api_key) and _is_openai_available()
        if openai_available:
            return "configured", {
                "type": "OpenAI",
                "model": settings.openai_model,
                "fallback": "Ollama",
            }

        if settings.openai_api_key and not openai_available:
            logger.warning("OpenAI unavailable in healthcheck. Using Ollama as active provider.")

        # Sem provider externo, validamos o fallback local que sera usado pela aplicacao.
        url = f"{settings.ollama_base_url}/api/tags"
        response = requests.get(url, timeout=2)
        if response.status_code == 200:
            models = response.json().get("models", [])
            return "connected", {
                "type": "Ollama",
                "model": settings.ollama_model,
                "available_models": len(models),
                "fallback_from": "OpenAI" if settings.openai_api_key else None,
            }
        return "unreachable", {"type": "Ollama"}
    except requests.exceptions.Timeout:
        logger.error("LLM health check timeout")
        return "timeout", {"message": "Request timeout"}
    except Exception as e:
        logger.error(f"LLM health check failed: {e}")
        return "failed", {"error": str(e)}


@router.get("/health", response_model=HealthCheck)
async def health_check(db: Session = Depends(get_db)) -> HealthCheck:
    """
    Comprehensive health check endpoint.

    Returns status of:
    - Application itself
    - PostgreSQL database
    - ChromaDB vector store
    - LLM (OpenAI or Ollama)

    Status Codes:
    - 200 OK: Everything healthy
    - 503 Service Unavailable: One or more dependencies degraded
    """
    logger.info("Health check requested")

    db_status, db_details = await check_database(db)
    chroma_status, chroma_details = await check_chromadb()
    llm_status, llm_details = await check_llm()

    overall_status = (
        "healthy"
        if db_status == "connected" and chroma_status == "connected" and llm_status in ["connected", "configured"]
        else "degraded"
    )

    logger.info(
        "Health check completed | status=%s database=%s chromadb=%s llm=%s",
        overall_status,
        db_status,
        chroma_status,
        llm_status,
    )

    return HealthCheck(
        status=overall_status,
        database=db_status,
        vectordb=chroma_status,
        llm=llm_status,
        timestamp=datetime.utcnow(),
    )
