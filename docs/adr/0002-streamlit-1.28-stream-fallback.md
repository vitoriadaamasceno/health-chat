# 2. Fallback de Streaming para Streamlit 1.28

- Status: Aceito
- Data: 2026-04-19

## Contexto

`frontend/requirements.txt` fixa `streamlit==1.28.1`. Essa versão **não
expõe** `st.write_stream`, que foi adicionado em 1.31. O front-end original
chamava `st.write_stream(token_gen)` diretamente, levando a
`AttributeError: module 'streamlit' has no attribute 'write_stream'` em
runtime, quebrando a UX do chat.

Atualizar Streamlit foi descartado para preservar a parity com o ambiente
Docker validado e evitar regressões em outros componentes (chat_message,
empty, markdown, etc.).

## Decisão

Foi extraído o módulo `frontend_app.ui.stream_renderer` com a função
`render_token_stream(token_gen)` que:

1. Detecta `st.write_stream` via `getattr` e usa quando disponível.
2. Caso contrário, faz render incremental com `st.empty().markdown(...)`.

A função é importada por `frontend_app.features.chat`, que assim deixa
de conhecer detalhes da versão do Streamlit.

## Consequências

- **Positivas:** funciona em 1.28 e em qualquer versão futura sem
  alterações; lógica isolada e testável (ver `frontend/tests/test_stream_renderer.py`).
- **Negativas:** o fallback re-renderiza o markdown a cada token; aceitável
  para respostas curtas/médias do chat.

## Alternativas consideradas

- Atualizar Streamlit para >= 1.31: arrasta mudanças em `chat_message`,
  componentes e dependências indiretas.
- Buffer único e exibição final: piora UX (perde percepção de progresso).
