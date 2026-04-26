"""
Custom exceptions for the application
"""
from fastapi import status


class ChatbotException(Exception):
    """Base exception for chatbot application"""

    pass


class DocumentProcessingError(ChatbotException):
    """Raised when document processing fails"""

    status_code = status.HTTP_400_BAD_REQUEST
    message = "Failed to process document"


class DocumentNotFoundError(ChatbotException):
    """Raised when document is not found"""

    status_code = status.HTTP_404_NOT_FOUND
    message = "Document not found"


class DocumentAlreadyExistsError(ChatbotException):
    """Raised when document already exists"""

    status_code = status.HTTP_409_CONFLICT
    message = "Document already exists"


class InvalidPDFError(ChatbotException):
    """Raised when PDF is invalid or corrupted"""

    status_code = status.HTTP_400_BAD_REQUEST
    message = "Invalid or corrupted PDF file"


class UserNotFoundError(ChatbotException):
    """Raised when user is not found"""

    status_code = status.HTTP_404_NOT_FOUND
    message = "User not found"


class ConversationNotFoundError(ChatbotException):
    """Raised when conversation is not found"""

    status_code = status.HTTP_404_NOT_FOUND
    message = "Conversation not found"


class RAGProcessingError(ChatbotException):
    """Raised when RAG pipeline fails"""

    status_code = status.HTTP_500_INTERNAL_SERVER_ERROR
    message = "Failed to process RAG pipeline"


class EmbeddingError(ChatbotException):
    """Raised when embedding generation fails"""

    status_code = status.HTTP_500_INTERNAL_SERVER_ERROR
    message = "Failed to generate embeddings"


class LLMError(ChatbotException):
    """Raised when LLM processing fails"""

    status_code = status.HTTP_500_INTERNAL_SERVER_ERROR
    message = "Failed to process LLM response"


class ChromaDBError(ChatbotException):
    """Raised when ChromaDB operation fails"""

    status_code = status.HTTP_500_INTERNAL_SERVER_ERROR
    message = "ChromaDB operation failed"


class FileUploadError(ChatbotException):
    """Raised when file upload fails"""

    status_code = status.HTTP_400_BAD_REQUEST
    message = "File upload failed"


class FileSizeExceededError(FileUploadError):
    """Raised when file size exceeds limit"""

    status_code = status.HTTP_413_REQUEST_ENTITY_TOO_LARGE
    message = "File size exceeds maximum allowed size"


class InvalidFileTypeError(FileUploadError):
    """Raised when file type is not allowed"""

    status_code = status.HTTP_400_BAD_REQUEST
    message = "File type not allowed"


class AuthenticationError(ChatbotException):
    """Raised when authentication fails"""

    status_code = status.HTTP_401_UNAUTHORIZED
    message = "Authentication failed"


class PermissionError(ChatbotException):
    """Raised when user lacks permission"""

    status_code = status.HTTP_403_FORBIDDEN
    message = "Permission denied"
