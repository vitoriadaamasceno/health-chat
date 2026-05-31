# Roadmap de Evolução da Arquitetura de IA

> Documento vivo. Última revisão: 2026-04-26.
> Escopo: backend RAG (`backend/app/`), ingestão de PDFs e frontend Streamlit.

## 1. Contexto e objetivo

Aplicação atual é um chatbot de vigilância em saúde onde o operador faz upload de PDFs e pergunta sobre o conteúdo. O backend implementa um RAG próprio (FastAPI + ChromaDB + OpenAI/Ollama). Este documento define o plano para evoluir a camada de IA com foco em:

1. Qualidade de recuperação e geração ancorada em evidências.
2. UX de conversa multi-turno com streaming.
3. Operação segura e observável.
4. Adoção criteriosa de frameworks (LangChain, LlamaIndex, LangGraph).

## Status de implementação (2026-04-26)

1. Fase 1 — ✅ Implementada
2. Fase 2 — ✅ Implementada com retrieval híbrido real (vetorial + Postgres FTS), query rewrite, citações inline e cross-encoder reranker opcional (`settings.reranker_enabled`)
3. Fase 3 — ✅ Implementada no backend e frontend com SSE e persistência de conversas
4. Fase 4 — ⚠️ Mantida como scaffold opcional com fallback sequencial por incompatibilidade atual de dependências do LangGraph
5. Fase 5 — ✅ Implementada com auth JWT opcional, rate limit, multi-tenant no Chroma por `user_id`, guardrails, cache de embeddings, tracing estruturado plugável e workflow de CI executando avaliação local

### Evidências rápidas no código
1. Embeddings provider + cache: [backend/app/services/embeddings.py](../backend/app/services/embeddings.py)
2. Chunking + OCR: [backend/app/services/chunking.py](../backend/app/services/chunking.py)
3. RAG com `strict_mode`, rewrite e metadados para citação: [backend/app/services/rag_service.py](../backend/app/services/rag_service.py)
4. Hybrid retrieval (RRF), guardrails, persistência de conversa e citações inline: [backend/app/services/chat_service.py](../backend/app/services/chat_service.py)
5. Endpoints de conversa e stream SSE: [backend/app/api/chat.py](../backend/app/api/chat.py)
6. Rate limit global: [backend/app/main.py](../backend/app/main.py), [backend/app/rate_limit.py](../backend/app/rate_limit.py)
7. Auth JWT opcional: [backend/app/dependencies.py](../backend/app/dependencies.py)
8. Avaliação local (golden set + runner): [backend/evaluation/golden_set.json](../backend/evaluation/golden_set.json), [backend/evaluation/run_local_eval.py](../backend/evaluation/run_local_eval.py)
9. Prompts versionados: [backend/app/prompts/answer_with_citations.md](../backend/app/prompts/answer_with_citations.md), [backend/app/prompts/no_context.md](../backend/app/prompts/no_context.md), [backend/app/prompts/rewrite_query.md](../backend/app/prompts/rewrite_query.md)
10. Índice de full-text search: [backend/alembic/versions/20260425_0002_document_chunks_fts_index.py](../backend/alembic/versions/20260425_0002_document_chunks_fts_index.py)
11. Tracing/observabilidade estruturada: [backend/app/services/observability.py](../backend/app/services/observability.py)
12. Reranker cross-encoder opcional: [backend/app/services/reranker.py](../backend/app/services/reranker.py)
13. Workflow de CI com testes e avaliação: [.github/workflows/backend-ci-full.yml](../.github/workflows/backend-ci-full.yml)

### Não-escopo
1. Fine-tuning de LLMs.
2. Suporte multi-modal (tabelas/imagens como entidades de primeira classe).
3. Formatos além de PDF na primeira onda.

---

## 2. Diagnóstico do estado atual

### Stack real em uso
1. API: FastAPI + SQLAlchemy + Postgres + Alembic.
2. Vetor store: ChromaDB em HTTP, com coleção versionada por provider e `embedding_version`.
3. LLM: OpenAI (`gpt-4o`) opcional + Ollama (`llama3.2:1b`) padrão local.
4. Ingestão: PyMuPDF (`fitz`) extraindo texto puro, chunking por slicing de 500 chars.
5. Frontend: Streamlit chamando REST.
6. LangChain está em [backend/requirements.txt](../backend/requirements.txt) **mas não é importado em lugar nenhum**. LangGraph e agents não existem.

### Pipeline atual da pergunta
Referência: [backend/app/api/chat.py](../backend/app/api/chat.py#L88).

1. Recebe `ChatRequest`.
2. Chama `RAGService.retrieve_relevant_context` (Chroma).
3. Busca vetorial no Chroma com filtro opcional por `document_id` e `user_id`.
4. Busca lexical no Postgres com `plainto_tsquery` e `to_tsvector('portuguese', text)`.
5. Re-rank híbrido via Reciprocal Rank Fusion e refinamento lexical em `_filter_sources_for_query`.
6. `RAGService.generate_response` valida formato estrito “bullet | Evidência: ...” e descarta saída fora do padrão.
7. Retorna `ChatResponse` com `sources`, `confidence` calibrada por heurística e `processing_time_ms`.

### Problemas críticos identificados
1. **LangGraph não ativo no runtime principal**: permanece em scaffold por conflito de dependências com a stack atual de LangChain.
2. ✅ Resolvido — observabilidade LLM com tracing estruturado em [backend/app/services/observability.py](../backend/app/services/observability.py); eventos compatíveis com Langfuse/Phoenix são emitidos como logs e podem ser exportados via collector.
3. ✅ Resolvido — workflow [.github/workflows/backend-ci-full.yml](../.github/workflows/backend-ci-full.yml) executa `pytest` e o runner de avaliação a cada push/PR.
4. ✅ Resolvido (opt-in) — cross-encoder reranker plugável em [backend/app/services/reranker.py](../backend/app/services/reranker.py); ativado via `settings.reranker_enabled`. `sentence-transformers` permanece dependência opcional para manter a imagem Docker leve.
5. **`confidence` ainda heurística**: usa scores normalizados do reranker quando disponível, mas sem calibração estatística formal (Platt scaling) — pendente.
6. **Validação estrita continua intencionalmente rígida** para preservar ancoragem documental no frontend.

---

## 3. Decisão sobre frameworks

### LangChain — parcialmente sim
1. **Usar** componentes utilitários: `RecursiveCharacterTextSplitter`, loaders (`PyMuPDFLoader`, `UnstructuredPDFLoader`), wrappers de embeddings (OpenAI/HF/Ollama), interfaces `VectorStore`/`BaseRetriever`.
2. **Não usar** chains monolíticas legadas. Preferir LCEL ou migrar a orquestração para LangGraph.
3. Hoje é dependência morta — manter só se realmente adotar.

### LlamaIndex — recomendado para reescrever retrieval
1. Melhor relação esforço/qualidade para “RAG sobre documentos”.
2. `SentenceWindowNodeParser`, `AutoMergingRetriever`, `ResponseSynthesizer`, integração nativa com Chroma/Qdrant e citação por nó.

### LangGraph — sim, na Fase 4
1. Adotar quando o fluxo deixar de ser linear: rewrite → retrieve → grade → generate → check → (loop).
2. Para Q&A puro de 1 PDF e 1 turno, é overkill.

### ReAct / Agents — não, por enquanto
1. Brilham com **múltiplas ferramentas**. Caso atual é responder com base no PDF.
2. Reavaliar quando surgirem: comparar PDFs, somar tabelas, cálculos clínicos, lookup externo.

### Vector store
1. Manter ChromaDB. Migrar para Qdrant **só** se precisar filtros avançados/escala.

---

## 4. Roadmap em 5 fases

### Fase 1 — Correções fundamentais (alto ROI, baixo esforço)
1. Substituir `_hash_embedding` por embeddings reais.
   - Prod: OpenAI `text-embedding-3-small`.
   - Dev/local: Ollama `nomic-embed-text` ou `bge-m3`.
   - Arquivos: [backend/app/services/rag_service.py](../backend/app/services/rag_service.py#L45), [backend/app/config.py](../backend/app/config.py#L26).
2. Chunking decente com `RecursiveCharacterTextSplitter` (chunk_size=800, overlap=120) preservando metadados (`document_id`, `page`, `section`, `bbox`).
   - Arquivo: [backend/app/api/documents.py](../backend/app/api/documents.py#L36).
3. Singleton de `RAGService` via `Depends(get_rag_service)`; reusar clientes Chroma/OpenAI.
   - Arquivos: [backend/app/dependencies.py](../backend/app/dependencies.py), [backend/app/api/chat.py](../backend/app/api/chat.py#L105), [backend/app/api/documents.py](../backend/app/api/documents.py#L146).
4. Filtro por `document_id` no retrieve (suportar “perguntar sobre este PDF”).
5. OCR fallback (Tesseract via `pytesseract` ou `ocrmypdf`) quando `page.get_text()` retornar vazio.
6. Aplicar `chunk_overlap` configurado em [backend/app/config.py](../backend/app/config.py#L83) (hoje ignorado).

#### Critérios de aceite — Fase 1
1. Teste A/B de retrieval com 20 perguntas: precision@5 ≥ 2× do baseline.
2. Tempo de upload de PDF de 50 páginas dentro do limite anterior + 30%.
3. PDFs escaneados passam a ser indexáveis.

---

### Fase 2 — Qualidade de resposta
1. Re-ranker cross-encoder (`BAAI/bge-reranker-base` local ou Cohere Rerank). Substitui o blend de [backend/app/api/chat.py](../backend/app/api/chat.py#L31).
2. Hybrid search implementado com Postgres full-text search + vetorial, fundido com Reciprocal Rank Fusion.
3. Query rewriting / HyDE antes do retrieve.
4. Citações inline `[doc:filename p.3 §2]` ligadas a `chunk_id` em vez de lista de fontes separada.
5. Validação estrita configurável: `strict_mode` opt-in por request, default off.
6. `confidence` calibrada (Platt scaling ou normalização baseada em score do reranker).

#### Critérios de aceite — Fase 2
1. Ragas: `faithfulness` ≥ 0.8 e `context_precision` ≥ 0.8 no golden set.
2. Diminuição da taxa de respostas “Evidência insuficiente” em casos onde havia evidência.

---

### Fase 3 — Conversa e UX
1. Implementar endpoints `/conversations` (hoje TODO em [backend/app/api/chat.py](../backend/app/api/chat.py#L148)) usando tabelas existentes em [backend/app/models/database.py](../backend/app/models/database.py#L75).
2. Persistir histórico em `Message`/`MessageSource`.
3. Condensar histórico (standalone question) antes do retrieve.
4. Streaming SSE em `/chat/stream`.
5. Frontend [frontend/streamlit_app.py](../frontend/streamlit_app.py) consumindo stream com `st.write_stream`.

#### Critérios de aceite — Fase 3
1. E2E multi-turno (3 turnos com referência anafórica) responde corretamente.
2. Primeiro token via SSE: < 1s com OpenAI, < 3s com Ollama.

---

### Fase 4 — Orquestração com LangGraph (opcional)
Grafo alvo:

```
START
  → rewrite_query
  → retrieve(hybrid)
  → rerank
  → grade_chunks
        ├─ score baixo → expand_query / HyDE → retrieve
        └─ score ok    → generate
  → check_grounding (LLM-as-judge curto)
        ├─ não-grounded → regenerate (prompt mais estrito)
        └─ grounded     → format_with_citations
  → END
```

1. Migrar lógica espalhada de [backend/app/api/chat.py](../backend/app/api/chat.py) e [backend/app/services/rag_service.py](../backend/app/services/rag_service.py) para nós explícitos.
2. Persistir state do grafo por `conversation_id` (checkpointer Postgres).

#### Critérios de aceite — Fase 4
1. Cobertura por testes de integração para cada nó e para o caminho de auto-correção.
2. Tracing por nó visível no Langfuse/Phoenix.

---

### Fase 5 — Operação, segurança e qualidade
1. Auth JWT opcional, multi-tenant por `user_id` com filtro no Chroma.
2. Rate limiting (`slowapi`) em `/chat` e `/documents/upload`.
3. Observabilidade LLM: Langfuse ou Phoenix (Arize) para traces, custo e latência por etapa.
4. Avaliação automatizada com Ragas (`faithfulness`, `answer_relevancy`, `context_precision`, `context_recall`) ou DeepEval em CI sobre golden set em [backend/evaluation/](../backend/evaluation/).
5. Guardrails: filtro de prompt injection, política de escopo, sanitização de snippets.
6. Cache de embeddings de query (Redis) para perguntas repetidas.
7. Remover `langchain*` de [backend/requirements.txt](../backend/requirements.txt) se não adotado, ou atualizar para versões correntes.

#### Critérios de aceite — Fase 5
1. Smoke de auth e rate limit verde em CI.
2. Suíte Ragas no CI com baseline registrado.
3. Traces visíveis em ambiente de staging.

---

## 5. Dívidas técnicas pontuais (do código atual)
1. ✅ Resolvido — `RAGService` é singleton via `Depends(get_rag_service)` em [backend/app/dependencies.py](../backend/app/dependencies.py).
2. ✅ Resolvido — imports de `SourceReference` movidos para o topo dos módulos.
3. ✅ Resolvido — `_keyword_overlap_score` usa `re.findall(r"\w+", ..., re.UNICODE)` com `unicodedata.normalize`.
4. ⚠️ Parcial — `confidence` agora considera scores do reranker quando habilitado; calibração estatística formal (Platt/Isotonic) segue pendente.
5. ✅ Resolvido — prompts movidos para `backend/app/prompts/*.md` carregados via `_load_prompt`.
6. ✅ Resolvido — `_build_assertion_from_evidence` substituído por extração genérica neutra baseada em `re.split` da primeira sentença do snippet.
7. ✅ Resolvido — exceções diferenciadas em `RAGService.__init__` (conexão `ConnectionError/OSError` vs abertura/criação de coleção).
8. ⚠️ `hash_embedding_dim` permanece configurável apenas como fallback de desenvolvimento; provedores reais (OpenAI 1536 / Ollama 768) já são padrão.
9. ✅ Resolvido — `delete_document_chunks` enumera ids no padrão `{document_id}:{idx}` via `collection.get(where=...)` e só recorre ao `where` em fallback.
10. ✅ Resolvido — `ChatResponse` expõe `llm_provider` e `llm_fallback_reason`; cliente é informado quando OpenAI cai para Ollama silenciosamente.

---

## 6. Métricas e avaliação contínua
1. Golden set inicial: ~30 perguntas anotadas com evidência esperada.
2. Métricas Ragas: `faithfulness`, `answer_relevancy`, `context_precision`, `context_recall`.
3. Métricas operacionais: latência p50/p95 por etapa, custo por chamada, taxa de “evidência insuficiente”.
4. Job semanal em CI registrando histórico para detectar regressão.

---

## 7. Plano de rollout e riscos

### Rollout
1. Fases 1–2 atrás de feature flag (`RAG_V2=true`).
2. Comparar lado a lado com pipeline atual via shadow traffic.
3. Promover a default quando Ragas e métricas operacionais validarem.

### Riscos e mitigação
1. **Custo OpenAI** sobe com embeddings/reranker → cache de embeddings, batch, opção Ollama em dev.
2. **Latência maior** com hybrid + rerank → paralelizar BM25/vector, limitar `top_k` antes do rerank.
3. **Quebra do contrato de resposta estrita** usado pelo frontend → manter `strict_mode` configurável e versionar API (`/api/v2/chat`).
4. **Migração de embeddings** invalida coleção Chroma → reindexar via job idempotente, marcar `embedding_version` em metadata.

---

## 8. Anexos

### 8.1 Exemplo de prompt versionado (estrutura sugerida)
```
backend/app/prompts/
  base_system.md
  answer_with_citations.md
  grade_chunks.md
  check_grounding.md
```

### 8.2 Schema de citação inline
```
- <afirmação> [doc:nome.pdf p.3 chunk:42]
```

### 8.3 Considerações em aberto
1. Embeddings padrão: OpenAI (qualidade) vs Ollama (custo). Recomendação: OpenAI em prod, Ollama em dev.
2. Manter validação literal? Recomendação: opt-in via `strict_mode=true`.
3. LlamaIndex vs código próprio + LangChain utils. Recomendação: LlamaIndex (menor superfície de código).
