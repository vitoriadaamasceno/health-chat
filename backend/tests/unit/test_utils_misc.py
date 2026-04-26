"""Cobertura de app.utils.exceptions e app.utils.logging."""
import logging

from app.utils import exceptions as exc_module
from app.utils import logging as logging_module


def test_all_custom_exceptions_have_attrs():
    classes = [
        exc_module.DocumentProcessingError,
        exc_module.DocumentNotFoundError,
        exc_module.DocumentAlreadyExistsError,
        exc_module.InvalidPDFError,
        exc_module.UserNotFoundError,
        exc_module.ConversationNotFoundError,
        exc_module.RAGProcessingError,
        exc_module.EmbeddingError,
        exc_module.LLMError,
        exc_module.ChromaDBError,
        exc_module.FileUploadError,
        exc_module.FileSizeExceededError,
        exc_module.InvalidFileTypeError,
        exc_module.AuthenticationError,
        exc_module.PermissionError,
    ]
    for cls in classes:
        instance = cls("oops")
        assert isinstance(instance, exc_module.ChatbotException)
        assert hasattr(instance, "status_code")
        assert hasattr(instance, "message")


def test_setup_logging_json(monkeypatch):
    from app import config

    monkeypatch.setattr(config.settings, "log_format", "json")
    logging_module.setup_logging()
    logger = logging_module.get_logger("teste")
    logger.info("ok")


def test_setup_logging_plain(monkeypatch):
    from app import config

    monkeypatch.setattr(config.settings, "log_format", "plain")
    logging_module.setup_logging()
    logging.getLogger().info("ok")
