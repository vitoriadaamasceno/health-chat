---
applyTo: "frontend/**/*.py"
description: Convenções do frontend Streamlit 1.28.1.
---

# Frontend Streamlit — convenções

## Versão (NÃO bumpar sem ADR)
Streamlit está pinado em **1.28.1**. Veja
[docs/adr/0002-streamlit-1.28-stream-fallback.md](../../docs/adr/0002-streamlit-1.28-stream-fallback.md)
— o `stream_renderer` depende de comportamento específico desta versão.
Qualquer upgrade requer novo ADR + revalidação do streaming SSE.

## Arquitetura
- Entrada: `frontend/streamlit_app.py` chama `frontend_app.app.main`.
- Estado global: `frontend_app/state.py` (use sempre, nunca
  `st.session_state[...]` espalhado).
- Configuração: `frontend_app/config.py` (lê `BACKEND_URL` etc.).
- Camadas:
  - `features/` — fluxos de UI (chat, documents).
  - `services/api_client.py` — único ponto de chamada HTTP ao backend.
    Nunca chame `requests`/`aiohttp` direto de uma feature.
  - `ui/` — apresentação pura (presenters, theme, stream_renderer).

## Padrões
- Toda nova chamada ao backend passa pelo `api_client`. Inclua timeout
  explícito e tratamento de erro de rede.
- Strings visíveis ao usuário em **pt-BR**.
- Não bloqueie a thread principal com chamadas síncronas longas — use o
  fluxo SSE existente para chat.

## Testes
```bash
docker compose run --rm --entrypoint "" \
  -v "$PWD/frontend/tests:/app/tests" \
  -e PYTHONPATH=/app frontend sh -c "pip install -q pytest && pytest tests -q"
```
