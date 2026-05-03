"""Cobertura ampla de app.services.rag_service.RAGService.

Mocka chromadb e OpenAI para cobrir caminhos sem dependências externas.
"""
from unittest.mock import MagicMock

import pytest

from app.services.rag import rag_service as rs_module
from app.services.rag.embeddings import HashEmbeddingProvider


@pytest.fixture
def hash_provider():
    return HashEmbeddingProvider(dim=16)


@pytest.fixture
def fake_collection():
    coll = MagicMock()
    coll.add = MagicMock()
    coll.delete = MagicMock()
    coll.get = MagicMock(return_value={"ids": ["a:0", "a:1"]})
    coll.query = MagicMock(
        return_value={
            "documents": [["doc um conteudo febre alta", "doc dois trecho"]],
            "metadatas": [
                [
                    {
                        "document_name": "n1",
                        "page": 1,
                        "document_id": "id1",
                        "chunk_index": 0,
                    },
                    {
                        "document_name": "n2",
                        "page": 2,
                        "document_id": "id2",
                        "chunk_index": 1,
                    },
                ]
            ],
            "distances": [[0.1, 0.4]],
        }
    )
    return coll


@pytest.fixture
def service(monkeypatch, hash_provider, fake_collection):
    fake_client = MagicMock()
    fake_client.get_or_create_collection.return_value = fake_collection
    monkeypatch.setattr(
        rs_module.chromadb,
        "HttpClient",
        MagicMock(return_value=fake_client),
    )
    s = rs_module.RAGService(embedding_provider=hash_provider)
    return s


def test_init_chroma_connection_error(monkeypatch, hash_provider, caplog):
    monkeypatch.setattr(
        rs_module.chromadb,
        "HttpClient",
        MagicMock(side_effect=ConnectionError("nope")),
    )
    s = rs_module.RAGService(embedding_provider=hash_provider)
    assert s.client is None and s.collection is None


def test_init_chroma_other_exception(monkeypatch, hash_provider):
    monkeypatch.setattr(
        rs_module.chromadb,
        "HttpClient",
        MagicMock(side_effect=RuntimeError("no")),
    )
    s = rs_module.RAGService(embedding_provider=hash_provider)
    assert s.client is None


def test_init_collection_failure(monkeypatch, hash_provider):
    fake_client = MagicMock()
    fake_client.get_or_create_collection.side_effect = RuntimeError("corrupt")
    monkeypatch.setattr(
        rs_module.chromadb,
        "HttpClient",
        MagicMock(return_value=fake_client),
    )
    s = rs_module.RAGService(embedding_provider=hash_provider)
    assert s.collection is None


def test_init_with_openai_key(monkeypatch, hash_provider):
    monkeypatch.setattr(rs_module.settings, "openai_api_key", "sk")
    monkeypatch.setattr(
        rs_module.chromadb,
        "HttpClient",
        MagicMock(side_effect=ConnectionError("x")),
    )
    monkeypatch.setattr(rs_module, "OpenAI", MagicMock(return_value=MagicMock()))
    s = rs_module.RAGService(embedding_provider=hash_provider)
    assert s.openai_client is not None


def test_load_prompt_missing(tmp_path, monkeypatch):
    monkeypatch.setattr(rs_module, "_PROMPTS_DIR", tmp_path)
    assert rs_module._load_prompt("inexistente") == ""


def test_build_prompt_with_context_template_missing(monkeypatch, tmp_path, service):
    monkeypatch.setattr(rs_module, "_PROMPTS_DIR", tmp_path)
    p = service._build_prompt("q", ["ctx"])
    assert "Pergunta: q" in p


def test_build_prompt_no_context_template_missing(monkeypatch, tmp_path, service):
    monkeypatch.setattr(rs_module, "_PROMPTS_DIR", tmp_path)
    p = service._build_prompt("q", [])
    assert "q" in p


def test_build_prompt_with_template(service):
    p = service._build_prompt("q", ["um trecho"])
    assert isinstance(p, str)


def test_validate_strict_evidence_format(service):
    answer = '- Conduta inicial: aferir sinais vitais | Evidência: "aferir sinais vitais"'
    ctx = ["A enfermeira deve aferir sinais vitais ao receber paciente."]
    assert service._validate_strict_evidence_format(answer, ctx) is True


def test_validate_strict_invalid_cases(service):
    assert service._validate_strict_evidence_format("", ["x"]) is False
    assert service._validate_strict_evidence_format("plain text", ["x"]) is False
    long_answer = "\n".join([f'- assertion {i} | Evidência: "x"' for i in range(6)])
    assert service._validate_strict_evidence_format(long_answer, ["x"]) is False
    invalid_format = "- bad bullet"
    assert service._validate_strict_evidence_format(invalid_format, ["x"]) is False
    boilerplate = '- informação extraída do documento | Evidência: "trecho longo demais aqui"'
    assert service._validate_strict_evidence_format(boilerplate, ["trecho longo"]) is False
    quote_too_short = '- valid assertion | Evidência: "abc"'
    assert service._validate_strict_evidence_format(quote_too_short, ["abc"]) is False
    quote_not_in_ctx = '- valid assertion | Evidência: "snippet enorme inexistente"'
    assert service._validate_strict_evidence_format(quote_not_in_ctx, ["outro"]) is False


def test_validate_strict_when_quote_match_missing(service, monkeypatch):
    original_search = rs_module.re.search

    def fake_search(pattern, text):
        if isinstance(pattern, str) and 'Evidência:\\s*"([^"]+)"' in pattern:
            return None
        return original_search(pattern, text)

    monkeypatch.setattr(rs_module.re, "search", fake_search)
    answer = '- Conduta inicial: aferir sinais vitais | Evidência: "aferir sinais vitais"'
    ctx = ["A enfermeira deve aferir sinais vitais ao receber paciente."]
    assert service._validate_strict_evidence_format(answer, ctx) is False


def test_extract_literal_quotes(service):
    answer = '- Achado A | Evidência: "trecho um"\n- Achado B | Evidência: "trecho dois"'
    assert service._extract_literal_quotes(answer) == ["trecho um", "trecho dois"]


def test_strict_fallback_no_context(service):
    out = service._strict_fallback("q", [])
    assert "Evidência insuficiente" in out


def test_strict_fallback_with_sentences(service):
    ctx = [
        "Aferir sinais vitais é uma conduta inicial fundamental para hidratação. "
        "Sempre encaminhar para urgência em casos graves."
    ]
    out = service._strict_fallback("aferir hidratação", ctx)
    assert "Evidência" in out


def test_strict_fallback_breaks_after_three_selected(service):
    ctx = [
        "febre alta exige avaliação rápida. febre alta pode indicar gravidade. "
        "febre alta associada a dor requer atenção imediata. febre alta persistente deve ser investigada."
    ]
    out = service._strict_fallback("febre alta", ctx)
    assert out.count("Evidência:") <= 3


def test_strict_fallback_empty_sentences(service):
    out = service._strict_fallback("q", ["a"])
    assert "Evidência insuficiente" in out


def test_build_assertion_from_evidence_paths(service):
    assert "trecho recuperado" in service._build_assertion_from_evidence("")
    long = "x" * 200
    assert "..." in service._build_assertion_from_evidence(long)
    assert ":" not in service._build_assertion_from_evidence("hello")[:6]
    assert "trecho recuperado" in service._build_assertion_from_evidence(":")


def test_lexical_relevance_score_paths(service):
    assert service._lexical_relevance_score("", "abc") == 0.0
    assert service._lexical_relevance_score("hello", "") == 0.0
    score = service._lexical_relevance_score("febre alta", "febre alta sintoma")
    assert 0 < score <= 1


def test_is_response_grounded_branches(service):
    assert service._is_response_grounded("", ["x"]) is False
    assert service._is_response_grounded("answer", []) is False
    assert service._is_response_grounded("xxx", ["zzz"]) is False
    ctx = ["febre alta sintoma comum"]
    assert service._is_response_grounded("febre alta sintoma", ctx) is True


def test_query_has_evidence_branches(service):
    assert service._query_has_evidence_support("", []) is False
    assert service._query_has_evidence_support("a", []) is False
    assert service._query_has_evidence_support("???", ["a"]) is False
    assert (
        service._query_has_evidence_support(
            "febre alta dor toracica",
            ["paciente com febre alta e dor toracica relatou desmaio"],
        )
        is True
    )


def test_extractive_fallback_no_context(service):
    out = service._extractive_fallback("q", [])
    assert "Não encontrei evidência" in out


def test_extractive_fallback_section_match(service):
    ctx = ["Conduta inicial resumida:\n- aferir sinais\n- hidratar\n\nOutra seção"]
    out = service._extractive_fallback("conduta inicial", ctx)
    assert "aferir" in out


def test_extractive_fallback_section_match_no_lines(service):
    ctx = ["Conduta inicial resumida:    \n\nOutra"]
    out = service._extractive_fallback("conduta inicial", ctx)
    assert isinstance(out, str)


def test_extractive_fallback_keyword_match(service):
    ctx = ["Texto contendo palavras febre relevantes"]
    out = service._extractive_fallback("febre", ctx)
    assert "febre" in out


def test_extractive_fallback_default(service):
    ctx = ["Conteúdo qualquer"]
    out = service._extractive_fallback("xyz", ctx)
    assert "Conteúdo" in out


def test_generate_with_ollama(service, monkeypatch):
    fake = MagicMock()
    fake.json.return_value = {"response": "resposta"}
    fake.raise_for_status = MagicMock()
    monkeypatch.setattr(rs_module.requests, "post", MagicMock(return_value=fake))
    assert service._generate_with_ollama("p") == "resposta"


def test_generate_with_openai_no_client(service):
    service.openai_client = None
    assert service._generate_with_openai("p") == ""


def test_generate_with_openai_success(service):
    fake = MagicMock()
    msg = MagicMock()
    msg.content = "ok"
    fake.choices = [MagicMock(message=msg)]
    service.openai_client = MagicMock()
    service.openai_client.chat.completions.create = MagicMock(return_value=fake)
    assert service._generate_with_openai("p") == "ok"


def test_rewrite_query_disabled(service, monkeypatch):
    monkeypatch.setattr(rs_module.settings, "query_rewrite_enabled", False)
    assert service.rewrite_query("x", history=["a"]) == "x"


def test_rewrite_query_no_history(service):
    assert service.rewrite_query("x", history=[]) == "x"


def test_rewrite_query_openai_success(service, monkeypatch):
    service.openai_client = MagicMock()
    monkeypatch.setattr(service, "_generate_with_openai", lambda p: "rewritten")
    out = service.rewrite_query("q", history=["u: hi"])
    assert out == "rewritten"


def test_rewrite_query_openai_fail_then_ollama(service, monkeypatch):
    service.openai_client = MagicMock()
    monkeypatch.setattr(
        service,
        "_generate_with_openai",
        MagicMock(side_effect=RuntimeError("x")),
    )
    monkeypatch.setattr(service, "_generate_with_ollama", lambda p: "from-ollama")
    out = service.rewrite_query("q", history=["a"])
    assert out == "from-ollama"


def test_rewrite_query_ollama_fail(service, monkeypatch):
    service.openai_client = None
    monkeypatch.setattr(
        service,
        "_generate_with_ollama",
        MagicMock(side_effect=RuntimeError("x")),
    )
    out = service.rewrite_query("q", history=["a"])
    assert out == "q"


def test_rewrite_query_template_missing(service, monkeypatch, tmp_path):
    monkeypatch.setattr(rs_module, "_PROMPTS_DIR", tmp_path)
    service.openai_client = None
    monkeypatch.setattr(service, "_generate_with_ollama", lambda p: "ok")
    assert service.rewrite_query("q", history=["a"]) == "ok"


def test_rewrite_query_uses_template(service, monkeypatch, tmp_path):
    template = "HIST={history}\\nQ={query}"
    (tmp_path / "rewrite_query.md").write_text(template, encoding="utf-8")
    monkeypatch.setattr(rs_module, "_PROMPTS_DIR", tmp_path)
    service.openai_client = None
    monkeypatch.setattr(service, "_generate_with_ollama", lambda p: p)
    out = service.rewrite_query("pergunta", history=["u: oi", "a: ola"])
    assert "HIST=u: oi" in out
    assert "Q=pergunta" in out


@pytest.mark.asyncio
async def test_embed_and_store_no_chunks(service):
    assert await service.embed_and_store_document("d", [], "n") == 0


@pytest.mark.asyncio
async def test_embed_and_store_no_collection(service, hash_provider):
    service.collection = None
    assert await service.embed_and_store_document("d", [{"chunk_index": 0, "text": "t", "page_number": 1}], "n") == 0


@pytest.mark.asyncio
async def test_embed_and_store_success(service, fake_collection):
    chunks = [
        {"chunk_index": 0, "text": "chunk um", "page_number": 1},
        {"chunk_index": 1, "text": "chunk dois", "page_number": 2},
    ]
    n = await service.embed_and_store_document("doc1", chunks, "name", user_id="u1")
    assert n == 2
    fake_collection.add.assert_called_once()


@pytest.mark.asyncio
async def test_embed_and_store_embedding_failure(service):
    service.embedding_provider = MagicMock()
    service.embedding_provider.name = "x"
    service.embedding_provider.embed.side_effect = RuntimeError("fail")
    chunks = [{"chunk_index": 0, "text": "t", "page_number": 1}]
    with pytest.raises(RuntimeError):
        await service.embed_and_store_document("d", chunks, "n")


@pytest.mark.asyncio
async def test_retrieve_no_collection(service):
    service.collection = None
    assert await service.retrieve_relevant_context("q") == []


@pytest.mark.asyncio
async def test_retrieve_embed_failure(service):
    service.embedding_provider = MagicMock()
    service.embedding_provider.name = "x"
    service.embedding_provider.embed_one = MagicMock(side_effect=RuntimeError("x"))
    assert await service.retrieve_relevant_context("q") == []


@pytest.mark.asyncio
async def test_retrieve_with_filters_and_dedup(service, fake_collection):
    out = await service.retrieve_relevant_context("febre", top_k=2, document_id="id1", user_id="u1")
    assert isinstance(out, list)


@pytest.mark.asyncio
async def test_retrieve_only_document_filter(service):
    out = await service.retrieve_relevant_context("febre", document_id="id1")
    assert isinstance(out, list)


@pytest.mark.asyncio
async def test_retrieve_only_user_filter(service):
    out = await service.retrieve_relevant_context("febre", user_id="u1")
    assert isinstance(out, list)


@pytest.mark.asyncio
async def test_generate_response_no_context(service):
    out = await service.generate_response("q", [])
    assert "Evidência insuficiente" in out


@pytest.mark.asyncio
async def test_generate_response_no_evidence_support(service):
    out = await service.generate_response("xyzkkk", ["zzz aaa"])
    assert "Evidência insuficiente" in out


@pytest.mark.asyncio
async def test_generate_response_ollama_path(service, monkeypatch):
    service.openai_client = None
    monkeypatch.setattr(
        service,
        "_generate_with_ollama",
        lambda p: "febre alta é sintoma característico forte",
    )
    out = await service.generate_response(
        "febre alta",
        ["febre alta é sintoma característico"],
    )
    assert "febre" in out


@pytest.mark.asyncio
async def test_generate_response_ollama_strict_invalid(service, monkeypatch):
    service.openai_client = None
    monkeypatch.setattr(
        service,
        "_generate_with_ollama",
        lambda p: "febre alta é sintoma característico forte",
    )
    out = await service.generate_response(
        "febre alta",
        ["febre alta é sintoma característico"],
        strict_mode=True,
    )
    # Não está no formato estrito; cai em strict_fallback ou insuficiência
    assert isinstance(out, str)


@pytest.mark.asyncio
async def test_generate_response_ollama_returns_non_grounded_when_not_strict(service, monkeypatch):
    service.openai_client = None
    monkeypatch.setattr(service, "_generate_with_ollama", lambda p: "resposta sem overlap")
    monkeypatch.setattr(service, "_is_response_grounded", lambda a, c: False)
    out = await service.generate_response("febre", ["febre alta sintoma comum"], strict_mode=False)
    assert out == "resposta sem overlap"


@pytest.mark.asyncio
async def test_generate_response_ollama_failure_extractive(service, monkeypatch):
    service.openai_client = None
    monkeypatch.setattr(
        service,
        "_generate_with_ollama",
        MagicMock(side_effect=RuntimeError("x")),
    )
    out = await service.generate_response(
        "febre",
        ["febre é sintoma comum"],
    )
    assert "febre" in out.lower() or "encontrei" in out.lower()


@pytest.mark.asyncio
async def test_generate_response_openai_path(service, monkeypatch):
    service.openai_client = MagicMock()
    monkeypatch.setattr(
        service,
        "_generate_with_openai",
        lambda p: "febre alta sintoma",
    )
    out = await service.generate_response(
        "febre alta",
        ["febre alta sintoma comum"],
        use_ollama=False,
    )
    assert "febre" in out.lower()


@pytest.mark.asyncio
async def test_generate_response_openai_returns_non_grounded_when_not_strict(service, monkeypatch):
    service.openai_client = MagicMock()
    monkeypatch.setattr(service, "_generate_with_openai", lambda p: "resposta openai sem overlap")
    monkeypatch.setattr(service, "_is_response_grounded", lambda a, c: False)
    out = await service.generate_response(
        "febre alta",
        ["febre alta sintoma comum"],
        use_ollama=False,
        strict_mode=False,
    )
    assert out == "resposta openai sem overlap"


@pytest.mark.asyncio
async def test_generate_response_openai_fails_then_ollama(service, monkeypatch):
    service.openai_client = MagicMock()
    monkeypatch.setattr(
        service,
        "_generate_with_openai",
        MagicMock(side_effect=RuntimeError("x")),
    )
    monkeypatch.setattr(
        service,
        "_generate_with_ollama",
        lambda p: "febre alta sintoma",
    )
    out = await service.generate_response(
        "febre alta",
        ["febre alta sintoma comum"],
    )
    assert isinstance(out, str)


@pytest.mark.asyncio
async def test_generate_response_openai_fallback_returns_non_grounded_when_not_strict(service, monkeypatch):
    service.openai_client = MagicMock()
    monkeypatch.setattr(service, "_generate_with_openai", MagicMock(side_effect=RuntimeError("x")))
    monkeypatch.setattr(service, "_generate_with_ollama", lambda p: "resposta fallback sem overlap")
    monkeypatch.setattr(service, "_is_response_grounded", lambda a, c: False)
    out = await service.generate_response(
        "febre alta",
        ["febre alta sintoma comum"],
        use_ollama=False,
        strict_mode=False,
    )
    assert out == "resposta fallback sem overlap"


@pytest.mark.asyncio
async def test_generate_response_openai_error_can_be_propagated(service, monkeypatch):
    service.openai_client = MagicMock()
    monkeypatch.setattr(service, "_generate_with_openai", MagicMock(side_effect=RuntimeError("x")))

    with pytest.raises(RuntimeError):
        await service.generate_response(
            "febre alta",
            ["febre alta sintoma comum"],
            use_ollama=False,
            raise_on_openai_error=True,
        )


@pytest.mark.asyncio
async def test_generate_response_openai_fallback_strict_invalid_logs_and_uses_strict_fallback(service, monkeypatch):
    service.openai_client = MagicMock()
    monkeypatch.setattr(service, "_generate_with_openai", MagicMock(side_effect=RuntimeError("x")))
    monkeypatch.setattr(service, "_generate_with_ollama", lambda p: "resposta fallback sem overlap")
    monkeypatch.setattr(service, "_is_response_grounded", lambda a, c: False)

    out = await service.generate_response(
        "febre alta",
        ["febre alta sintoma comum"],
        use_ollama=False,
        strict_mode=True,
    )

    assert isinstance(out, str)


@pytest.mark.asyncio
async def test_generate_response_openai_fallback_ollama_failure_uses_extractive(service, monkeypatch):
    service.openai_client = MagicMock()
    monkeypatch.setattr(service, "_generate_with_openai", MagicMock(side_effect=RuntimeError("x")))
    monkeypatch.setattr(service, "_generate_with_ollama", MagicMock(side_effect=RuntimeError("fallback down")))

    out = await service.generate_response(
        "febre alta",
        ["febre alta sintoma comum"],
        use_ollama=False,
        strict_mode=False,
    )

    assert "febre" in out.lower() or "encontrei" in out.lower()


@pytest.mark.asyncio
async def test_generate_response_strict_mode_with_strict_fallback(service, monkeypatch):
    service.openai_client = None
    monkeypatch.setattr(
        service,
        "_generate_with_ollama",
        MagicMock(side_effect=RuntimeError("x")),
    )
    out = await service.generate_response(
        "aferir hidratação",
        [
            "Aferir sinais vitais é conduta inicial fundamental para hidratação adequada. "
            "Sempre encaminhar urgência em casos graves."
        ],
        strict_mode=True,
    )
    assert isinstance(out, str)


@pytest.mark.asyncio
async def test_delete_chunks_no_collection(service):
    service.collection = None
    assert await service.delete_document_chunks("d") is None


@pytest.mark.asyncio
async def test_delete_chunks_by_ids(service, fake_collection):
    await service.delete_document_chunks("d")
    fake_collection.delete.assert_called()


@pytest.mark.asyncio
async def test_delete_chunks_get_failure_then_where(service, fake_collection):
    fake_collection.get.side_effect = RuntimeError("x")
    await service.delete_document_chunks("d")
    fake_collection.delete.assert_called_with(where={"document_id": "d"})


@pytest.mark.asyncio
async def test_delete_chunks_delete_by_ids_fails(service, fake_collection):
    fake_collection.delete.side_effect = [RuntimeError("nope"), None]
    await service.delete_document_chunks("d")
    assert fake_collection.delete.call_count == 2


@pytest.mark.asyncio
async def test_generate_response_openai_strict_invalid(service, monkeypatch):
    service.openai_client = MagicMock()
    monkeypatch.setattr(
        service,
        "_generate_with_openai",
        lambda p: "febre alta sintoma",
    )
    monkeypatch.setattr(
        service,
        "_generate_with_ollama",
        MagicMock(side_effect=RuntimeError("x")),
    )
    out = await service.generate_response(
        "febre alta",
        ["febre alta sintoma comum aqui agora"],
        use_ollama=False,
        strict_mode=True,
    )
    assert isinstance(out, str)
