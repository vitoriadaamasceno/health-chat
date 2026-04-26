"""Cobertura de app.config.Settings.get_cors_origins e has_external_llm."""
from app.config import Settings


def test_cors_origins_dev_default():
    s = Settings()
    assert isinstance(s.get_cors_origins(), list)


def test_cors_origins_production_with_default_returns_empty(capsys):
    s = Settings(environment="production")
    assert s.get_cors_origins() == []
    captured = capsys.readouterr()
    assert "CORS_ORIGINS" in captured.out


def test_cors_origins_production_custom():
    s = Settings(environment="production", cors_origins=["https://x.com"])
    assert s.get_cors_origins() == ["https://x.com"]


def test_has_external_llm_true():
    s = Settings(openai_api_key="sk-xxx")
    assert s.has_external_llm() is True


def test_has_external_llm_false():
    s = Settings(openai_api_key=None)
    assert s.has_external_llm() is False
