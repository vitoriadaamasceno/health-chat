---
applyTo: "backend/app/services/**/*.py"
description: Padrões específicos para o pipeline RAG (retrieval, ranking, geração).
---

# Pipeline RAG — guard-rails

Antes de mexer aqui, leia [docs/adr/0001-hybrid-retrieval-with-fallback.md](../../docs/adr/0001-hybrid-retrieval-with-fallback.md)
e [docs/adr/0003-extracted-collaborators-srp.md](../../docs/adr/0003-extracted-collaborators-srp.md).

## Retrieval híbrido (não regredir)
- `ChatService._retrieve_sources` combina **vetorial (Chroma) + FTS Postgres
  + fallback lexical** via Reciprocal Rank Fusion. Não remova nenhuma das
  três fontes sem ADR.
- Se o FTS lançar exceção ou retornar vazio, o fallback lexical (overlap de
  palavras-chave) **deve continuar ativo**.
- Score híbrido é recomputado em `SourceFilter` (`hybrid_alpha` em
  `settings`, default 0.65 vetorial / 0.35 lexical).

## Embeddings
- Provider é resolvido por `build_embedding_provider()` segundo
  `settings.embedding_provider` (`auto|openai|ollama|hash`). O default `auto`
  escolhe OpenAI > Ollama > hash.
- Coleção do Chroma é versionada por
  `chatbot_documents_{embedding_version}_{provider_slug}`. **Bumpe
  `embedding_version`** quando mudar provider/modelo/dimensão.

## Geração & groundedness
- Use os templates em `backend/app/prompts/*.md` via `_load_prompt(name)`.
  Edits de prompt **não** ficam hardcoded em Python — atualize o `.md`.
- Resposta deve citar fontes inline (`[Fonte N]`) tied to retrieved
  context IDs. Mesmo na resposta de "evidência insuficiente", preserve
  qualquer citação válida.
- Não suprima a string canônica `"Evidência insuficiente"` — o
  `Guardrails.is_insufficient_evidence` depende dela para limpar `sources`.

## Resiliência
- Cliente Chroma pode estar indisponível (ver CI sem container Chroma).
  Sempre degrade graciosamente (`logger.warning` + fallback DB-only),
  nunca exploda na inicialização.
- LLM Ollama pode falhar por OOM (modelos grandes em dev). Mantenha o
  fallback extrativo do `RAGService` funcional.

## Observabilidade
- Use `with trace_step("nome", **kwargs) as span:` para qualquer etapa
  cara (rewrite, retrieve, generate). Não introduza logging estruturado
  paralelo — passe pelo `observability`.

## Testes obrigatórios para mudanças no pipeline
1. `pytest -q -m "not e2e"` (unit + integração).
2. `PYTHONPATH=/app python tests/e2e/evaluation/run_local_eval.py` (golden set smoke, dentro do container backend em `/app`).
3. **E2E**: rode localmente OU adicione a label `run-e2e` no PR para
   acionar o job `e2e` no CI (ver `.github/workflows/backend-ci-full.yml`).
