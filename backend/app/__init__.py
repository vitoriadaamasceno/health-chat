"""
Chatbot RAG Backend Package
"""

__version__ = "0.1.0"
__author__ = "Chatbot Team"
__description__ = "Health Surveillance Chatbot with RAG capabilities"

# Import main components for easier access
from app.config import settings
from app.db import get_db, init_db
from app.utils.logging import get_logger, setup_logging

__all__ = [
    "settings",
    "get_db",
    "init_db",
    "get_logger",
    "setup_logging",
]

