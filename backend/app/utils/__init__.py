"""
Utilities package for Chatbot RAG
"""

from app.utils.exceptions import (
    ChatbotException,
    ChromaDBError,
    DocumentNotFoundError,
    DocumentProcessingError,
    EmbeddingError,
    FileUploadError,
    InvalidPDFError,
    LLMError,
    RAGProcessingError,
)
from app.utils.logging import get_logger, setup_logging
from app.utils.validators import (
    FileValidation,
    validate_email,
    validate_filename,
    validate_password,
    validate_pdf_filename,
)

__all__ = [
    "setup_logging",
    "get_logger",
    "validate_email",
    "validate_filename",
    "validate_pdf_filename",
    "validate_password",
    "FileValidation",
    "ChatbotException",
    "DocumentProcessingError",
    "DocumentNotFoundError",
    "InvalidPDFError",
    "RAGProcessingError",
    "EmbeddingError",
    "LLMError",
    "ChromaDBError",
    "FileUploadError",
]
