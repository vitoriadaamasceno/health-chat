# 1. Recuperação Híbrida com Fallback Lexical

- Status: Aceito
- Data: 2026-04-19

## Contexto

A base de documentos contém PDFs de saúde pública (ex.: `guia-vigilancia-saude.pdf`)
com vocabulário técnico (CID, nomes de doenças, transmissão, etc.). Buscas
puramente vetoriais sofrem com perguntas longas em linguagem natural, e o
índice FTS do Postgres usa `plainto_tsquery`, que pode retornar resultado
vazio quando a query inteira não casa com nenhum termo lematizado.

O resultado prático era a resposta canônica
"Evidência insuficiente nos trechos recuperados" mesmo quando o documento
continha a informação procurada.

## Decisão

A camada `ChatService._retrieve_sources` combina três fontes:

1. **Vetorial (ChromaDB)** — recall semântico.
2. **Lexical FTS (Postgres `tsvector` / `plainto_tsquery`)** — precisão em
   termos técnicos.
3. **Fallback por sobreposição de palavras-chave** — usado quando o FTS
   devolve lista vazia ou lança exceção.

A fusão é feita por **Reciprocal Rank Fusion**, e em seguida o
`SourceFilter` recalcula um score híbrido (`0.6 * vetorial + 0.4 * lexical`).
Se o threshold descartar todos os candidatos, o filtro devolve os
melhores ranqueados — mantendo a decisão final de groundedness no
prompt + validador.

## Consequências

- **Positivas:** maior recall em perguntas longas, sem regredir precisão
  em termos curtos; comportamento robusto a falhas do FTS.
- **Negativas:** ranking final depende de heurística adicional (overlap),
  que pode favorecer respostas com vocabulário comum. Mitigado pela
  validação estrita de evidência no `RAGService`.

## Alternativas consideradas

- Trocar `plainto_tsquery` por `websearch_to_tsquery`: melhora marginal,
  mas continua sensível a stop-words.
- Eliminar FTS e depender só de vetores: piora precisão em termos
  específicos como "CID-10 A50".
