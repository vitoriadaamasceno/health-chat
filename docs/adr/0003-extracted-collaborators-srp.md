# 3. Colaboradores Extraídos do `ChatService` (SRP + DIP)

- Status: Aceito
- Data: 2026-04-19

## Contexto

`ChatService` acumulava: orquestração do fluxo de chat, sanitização de
input, detecção de prompt-injection, classificação de respostas
"insuficientes", scoring lexical e filtragem de fontes. Isso violava o
Single Responsibility Principle e dificultava testes unitários
(qualquer teste exigia instanciar o serviço inteiro com `RAGService`,
ChromaDB, embeddings etc.).

## Decisão

Extrair dois colaboradores puros, sem dependências de I/O, em
`backend/app/services/`:

| Módulo | Responsabilidade |
|---|---|
| `guardrails.Guardrails` | `sanitize_user_message`, `is_insufficient_evidence` |
| `source_filter.SourceFilter` | `keyword_overlap_score`, `normalize_snippet`, `filter` |

`ChatService.__init__` aceita esses colaboradores via parâmetros
opcionais (Dependency Injection). Defaults instanciam as classes
concretas, mantendo retrocompatibilidade com todos os call-sites
existentes (`get_chat_service`, testes, etc.).

Os métodos privados antigos (`_apply_guardrails`,
`_is_insufficient_evidence`, `_keyword_overlap_score`,
`_normalize_snippet`, `_filter_sources_for_query`) permanecem como
adaptadores finos para os colaboradores — preservam a suíte de
testes existente e habilitam stubs por monkeypatch.

## Consequências

- **Positivas:**
  - Cada colaborador é testável de forma isolada (`tests/unit/test_guardrails.py`,
    `tests/unit/test_source_filter.py`).
  - Substituição trivial em testes (mock de `Guardrails`/`SourceFilter`
    via construtor).
  - `ChatService` fica focado em orquestração.
- **Negativas:**
  - Duas classes a mais no namespace de `services/`. Aceitável dado o
    ganho de coesão.

## Alternativas consideradas

- Mover lógica para funções soltas em um único módulo "utils": piora
  testabilidade e dificulta extensão (ex.: customizar threshold).
- Criar Protocols formais antes de extrair: adiamos para o momento em
  que houver uma segunda implementação real.
