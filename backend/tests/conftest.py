"""
Test fixtures and configuration for pytest
"""
import sys
from pathlib import Path

import pytest

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))


# NOTA: Não redefinir a fixture `event_loop` aqui.
# Uma fixture session-scoped fecha o loop após o primeiro arquivo de teste
# e quebra todos os testes async dos arquivos seguintes
# (RuntimeError: Event loop is closed). Em pytest-asyncio>=0.23, deixar
# a fixture default (function-scoped) é o comportamento correto.


@pytest.fixture
def sample_pdf_path():
    """Path to a sample PDF for testing"""
    # This would be populated with actual test fixtures
    return "tests/fixtures/sample.pdf"


@pytest.fixture
def sample_chunks():
    """Sample text chunks for testing"""
    return [
        "Este é um exemplo de sintoma de COVID-19: febre alta acima de 37.8°C",
        "Outro sintoma comum é tosse seca e dificuldade para respirar",
        "A perda de olfato e paladar também são sinais característicos",
    ]


@pytest.fixture
def sample_query():
    """Sample user query for testing"""
    return "Quais são os sintomas principais de COVID-19?"


@pytest.fixture
def sample_document_metadata():
    """Sample document metadata"""
    return {
        "id": "doc-123",
        "filename": "protocol-covid-19.pdf",
        "pages": 45,
        "file_size": 2048000,
        "description": "Official COVID-19 protocol",
    }
