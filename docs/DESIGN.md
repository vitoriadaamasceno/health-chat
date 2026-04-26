# Design Document

> Documento curto de design da aplicação. Complementa
> [ARCHITECTURE.md](ARCHITECTURE.md) (visão geral) e
> [DIAGRAMS.md](DIAGRAMS.md) (fluxos visuais). Aqui ficam decisões de
> projeto, contratos entre camadas e como a base se mantém alinhada a
> Clean Code, Clean Architecture e SOLID **sem** sacrificar a estrutura
> atual.

## 1. Princípios aplicados

- **Single Responsibility**: cada módulo expõe uma responsabilidade clara
  (ex.: [chat_service.py](../backend/app/services/chat_service.py) orquestra
  RAG; [embeddings.py](../backend/app/services/embeddings.py) só lida com
  providers de embedding).
- **Open/Closed**: novos providers de LLM ou embeddings são plugáveis via
  fábrica (`build_embedding_provider`) sem alterar o serviço de chat.
- **Dependency Inversion**: o `ChatService` depende da abstração
  `RAGService` e recebe-a por injeção (ver
  [dependencies.py](../backend/app/dependencies.py)).
- **Interface Segregation**: o cliente HTTP do frontend
  ([api_client.py](../frontend/frontend_app/services/api_client.py)) expõe
  apenas os métodos que a UI consome.
- **Clean Code**: nomes descritivos, funções pequenas, ausência de
  comentários redundantes, validação somente nas bordas (upload, chat
  request) e fail-fast em entradas inválidas.

## 2. Camadas

### Backend (FastAPI)

| Camada | Pasta | Responsabilidade |
|--------|-------|------------------|
| API | `backend/app/api` | Roteamento HTTP, validação de payload, rate limiting |
| Aplicação | `backend/app/services` | Orquestração de RAG, chat, chunking, observabilidade |
| Colaboradores | `backend/app/services/guardrails.py`, `backend/app/services/source_filter.py` | Componentes puros injetados no `ChatService` (SRP/DIP) |
| Domínio (modelos) | `backend/app/models` | Schemas Pydantic e ORM SQLAlchemy |
| Infra | `backend/app/db.py`, `backend/app/repositories.py` | Persistência e integrações |
| Configuração | `backend/app/config.py` | Settings tipados via Pydantic |

Regras:

- A camada de **API** nunca acessa o banco diretamente — sempre via
  `Repository` ou `Service`.
- A camada de **serviço** não importa nada de `app.api`.
- LLM e Vector Store são acessados somente pelo `RAGService`.

### Frontend (Streamlit)

| Camada | Pasta | Responsabilidade |
|--------|-------|------------------|
| Entry point | `frontend/streamlit_app.py` | Boot do app |
| Composição | `frontend/frontend_app/app.py` | Composição de páginas e estado global |
| Features | `frontend/frontend_app/features` | `chat`, `documents` (UI de cada caso de uso) |
| UI | `frontend/frontend_app/ui` | Apresentação pura (tema, presenters, `stream_renderer`) |
| Serviços | `frontend/frontend_app/services` | Cliente HTTP do backend |
| Estado/Config | `frontend/frontend_app/state.py`, `config.py` | Sessão e flags |

A UI nunca chama `requests` diretamente — sempre passa pelo `ApiClient`.

## 3. Fluxo principal de uma pergunta

```mermaid
sequenceDiagram
    participant U as Usuário
    participant F as Streamlit
    participant API as FastAPI /api/chat
    participant CS as ChatService
    participant RS as RAGService
    participant V as ChromaDB
    participant DB as Postgres FTS
    participant LLM as Ollama/OpenAI

    U->>F: Envia pergunta
    F->>API: POST /chat (use_ollama, document_id)
    API->>CS: handle_chat()
    CS->>RS: rewrite_query()
    CS->>RS: retrieve_relevant_context()
    par
        RS->>V: query embeddings
        CS->>DB: FTS (com fallback lexical)
    end
    CS->>CS: RRF merge + filtro com fallback
    CS->>RS: generate_response()
    RS->>LLM: prompt grounded
    LLM-->>RS: resposta
    RS-->>CS: resposta validada (groundedness)
    CS-->>API: ChatResponse + sources
    API-->>F: streaming SSE / JSON
    F-->>U: resposta + fontes
```

## 4. Decisões importantes

### 4.1. Recuperação híbrida com fallback lexical
- **Problema**: pergunta longa em linguagem natural pode não casar no
  `tsquery` do Postgres, retornando 0 fontes e disparando "Evidência
  insuficiente".
- **Decisão**: se o FTS retornar vazio, cair automaticamente em busca por
  sobreposição de palavras. Se o filtro final descartar todas as fontes,
  manter os melhores candidatos para a etapa de groundedness decidir.
- **Trade-off**: pequeno aumento de ruído contra a forte queda de falsos
  negativos. A validação final por evidência literal continua ativa.
- Implementação: [`_retrieve_from_db`](../backend/app/services/chat_service.py)
  e [`SourceFilter`](../backend/app/services/source_filter.py).
  Decisão completa em [ADR 0001](adr/0001-hybrid-retrieval-with-fallback.md).

### 4.2. Streaming compatível com Streamlit 1.28
- O frontend usa Streamlit 1.28.1 (pinned no
  [requirements.txt](../frontend/requirements.txt)), que **não** expõe
  `st.write_stream`. A renderização foi extraída para
  [stream_renderer.py](../frontend/frontend_app/ui/stream_renderer.py)
  (`render_token_stream`), que prefere `write_stream` se existir, ou faz
  render incremental via `st.empty().markdown(...)` caso contrário.
  Detalhes em [ADR 0002](adr/0002-streamlit-1.28-stream-fallback.md).

### 4.3. Guardrails e modo estrito
- A sanitização de input e a detecção da resposta canônica de evidência
  insuficiente vivem em
  [`Guardrails`](../backend/app/services/guardrails.py), injetado no
  `ChatService` (DIP). A filtragem de fontes vive em
  [`SourceFilter`](../backend/app/services/source_filter.py).
- O prompt em
  [answer_with_citations.md](../backend/app/prompts/answer_with_citations.md)
  obriga a resposta a vir em tópicos com citação literal.
- O `RAGService` verifica `_is_response_grounded` e, em modo estrito,
  `_validate_strict_evidence_format`. Se falhar, devolve a frase canônica
  de evidência insuficiente.
- Decisão registrada em [ADR 0003](adr/0003-extracted-collaborators-srp.md).

## 5. Estratégia de testes

| Nível | Onde | Como executar |
|-------|------|---------------|
| Unitário (backend) | `backend/tests/unit` | `pytest backend/tests/unit -q` |
| API (backend) | `backend/tests/test_api.py` | `pytest backend/tests -q -m "not e2e"` |
| Unitário (frontend) | `frontend/tests` | `pytest frontend/tests -q` |
| E2E RAG | `backend/tests/e2e/test_rag_e2e.py` | `RUN_E2E=1 pytest backend/tests/e2e -m e2e` |

O E2E:

1. Verifica `/api/health`.
2. Faz upload de `guia-vigilancia-saude.pdf` (raiz do repo) se ainda não
   indexado.
3. Pergunta "Qual é o código CID-10 da sífilis congênita...?" e valida
   que a resposta contém `A50` e que vieram fontes.

## 6. Próximas evoluções sugeridas

- Mover para Streamlit ≥ 1.31 e remover o fallback de streaming.
- Persistir métricas de qualidade do RAG (golden set) num dashboard.
- Adicionar autenticação JWT (já previsto, hoje opcional).
- Substituir o provider de embeddings `hash` por um modelo local default
  (ex.: `nomic-embed-text` via Ollama) no perfil `auto`.
