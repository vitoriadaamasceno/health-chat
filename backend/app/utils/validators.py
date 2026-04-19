"""
Custom validators for request validation
"""
from pydantic import field_validator, model_validator
from typing import Optional, List
import re


def validate_email(email: str) -> str:
    """Validate email format"""
    pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    if not re.match(pattern, email):
        raise ValueError("Invalid email format")
    return email.lower()


def validate_filename(filename: str) -> str:
    """Validate filename is safe and contains allowed characters"""
    # Allow only alphanumeric, hyphens, underscores, and dots
    if not re.match(r'^[\w\-. ]+$', filename):
        raise ValueError("Filename contains invalid characters")
    return filename.strip()


def validate_pdf_filename(filename: str) -> str:
    """Validate PDF filename"""
    filename = validate_filename(filename)
    if not filename.lower().endswith('.pdf'):
        raise ValueError("File must be a PDF")
    return filename


def validate_password(password: str) -> str:
    """
    Validate password strength
    Requirements:
    - At least 8 characters
    - At least one uppercase letter
    - At least one lowercase letter
    - At least one digit
    - At least one special character
    """
    if len(password) < 8:
        raise ValueError("Password must be at least 8 characters long")
    
    if not re.search(r'[A-Z]', password):
        raise ValueError("Password must contain at least one uppercase letter")
    
    if not re.search(r'[a-z]', password):
        raise ValueError("Password must contain at least one lowercase letter")
    
    if not re.search(r'\d', password):
        raise ValueError("Password must contain at least one digit")
    
    if not re.search(r'[!@#$%^&*(),.?":{}|<>]', password):
        raise ValueError("Password must contain at least one special character")
    
    return password


def validate_chunk_size(chunk_size: int) -> int:
    """Validate chunk size for document processing"""
    if chunk_size < 100:
        raise ValueError("Chunk size must be at least 100 tokens")
    if chunk_size > 2000:
        raise ValueError("Chunk size must not exceed 2000 tokens")
    return chunk_size


def validate_retrieval_top_k(top_k: int) -> int:
    """Validate retrieval top-k parameter"""
    if top_k < 1:
        raise ValueError("top_k must be at least 1")
    if top_k > 20:
        raise ValueError("top_k must not exceed 20")
    return top_k


def validate_similarity_score(score: float) -> float:
    """Validate similarity score threshold"""
    if not (0.0 <= score <= 1.0):
        raise ValueError("Similarity score must be between 0 and 1")
    return score


class FileValidation:
    """File validation utilities"""
    
    ALLOWED_EXTENSIONS = {'.pdf'}
    MAX_FILE_SIZE_MB = 50
    
    @classmethod
    def validate_extension(cls, filename: str) -> bool:
        """Check if file extension is allowed"""
        from pathlib import Path
        ext = Path(filename).suffix.lower()
        return ext in cls.ALLOWED_EXTENSIONS
    
    @classmethod
    def validate_size(cls, file_size_bytes: int) -> bool:
        """Check if file size is within limit"""
        max_bytes = cls.MAX_FILE_SIZE_MB * 1024 * 1024
        return file_size_bytes <= max_bytes
    
    @classmethod
    def get_size_in_mb(cls, file_size_bytes: int) -> float:
        """Convert bytes to MB"""
        return file_size_bytes / (1024 * 1024)
