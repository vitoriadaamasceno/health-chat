"""
Global exception handlers for FastAPI application
"""
import logging

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.utils.exceptions import ChatbotException
from app.utils.logging import get_logger

logger = get_logger(__name__)


def register_exception_handlers(app: FastAPI):
    """Register all exception handlers to the FastAPI app"""

    @app.exception_handler(ChatbotException)
    async def chatbot_exception_handler(request: Request, exc: ChatbotException):
        """Handle custom chatbot exceptions"""
        logger.warning(
            "ChatbotException",
            error_type=exc.__class__.__name__,
            message=str(exc),
            path=request.url.path,
        )
        return JSONResponse(
            status_code=getattr(exc, "status_code", 500),
            content={
                "error": exc.__class__.__name__,
                "message": getattr(exc, "message", str(exc)),
                "detail": str(exc) if str(exc) != exc.__class__.__name__ else None,
            },
        )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        request: Request, exc: RequestValidationError
    ):
        """Handle Pydantic validation errors"""
        logger.warning(
            "ValidationError",
            path=request.url.path,
            errors=exc.errors(),
        )
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content={
                "error": "ValidationError",
                "message": "Request validation failed",
                "details": exc.errors(),
            },
        )

    @app.exception_handler(Exception)
    async def general_exception_handler(request: Request, exc: Exception):
        """Handle unexpected exceptions"""
        logger.error(
            "UnexpectedException",
            error_type=exc.__class__.__name__,
            message=str(exc),
            path=request.url.path,
            exc_info=True,
        )
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={
                "error": "InternalServerError",
                "message": "An unexpected error occurred",
                "detail": str(exc) if str(exc) else None,
            },
        )


# Usage in main.py:
#
# from app.middleware.exceptions import register_exception_handlers
#
# app = FastAPI(...)
# register_exception_handlers(app)
