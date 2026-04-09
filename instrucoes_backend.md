# Chatbot de Vigilância em Saúde (RAG)

## Resumo da Ideia

A aplicação é um **chatbot inteligente de vigilância em saúde** baseado em RAG (Retrieval-Augmented Generation). O sistema permite que profissionais de saúde ou cidadãos façam upload de documentos oficiais (editais, notas técnicas, protocolos clínicos de vigilância sanitária/epidemiológica) e, em seguida, interajam via chat fazendo perguntas sobre sintomas. O sistema busca nos documentos indexados os trechos mais relevantes e, com auxílio de um modelo de linguagem (LLM), formula uma resposta com possível diagnóstico ou orientação — sempre referenciando a fonte documental.

---

## Arquitetura Geral

A aplicação tem 3 grandes blocos:

1. **Ingestão de Documentos** — upload, processamento e indexação dos editais/documentos
2. **Retrieval (Busca Semântica)** — encontrar os trechos mais relevantes nos documentos
3. **Geração de Resposta (LLM)** — usar um modelo de linguagem para formular o diagnóstico/resposta baseado nos trechos encontrados

---

## Stack Recomendada

| Camada | Tecnologia |
|---|---|
| **Backend** | Python (FastAPI) |
| **Frontend/Chat** | React, Next.js ou Streamlit (para protótipo rápido) |
| **Processamento de PDF** | PyMuPDF, pdfplumber ou unstructured |
| **Embeddings** | OpenAI text-embedding-3-small ou modelos open-source como sentence-transformers |
| **Banco Vetorial** | ChromaDB, Qdrant, Pinecone ou pgvector (PostgreSQL) |
| **LLM** | OpenAI GPT-4o, Claude, ou modelos locais via Ollama (ex: Llama 3) |
| **Orquestração RAG** | LangChain ou LlamaIndex |

---

## Requisitos Funcionais (RF)

| ID | Requisito |
|---|---|
| **RF01** | O sistema deve permitir o **upload de documentos** em formato PDF (editais, protocolos, notas técnicas). |
| **RF02** | O sistema deve **processar e indexar** automaticamente os documentos enviados, extraindo texto e dividindo em trechos (chunks). |
| **RF03** | O sistema deve fornecer uma **interface de chat** onde o usuário pode digitar perguntas em linguagem natural. |
| **RF04** | O sistema deve realizar **busca semântica** nos documentos indexados para encontrar trechos relevantes à pergunta do usuário. |
| **RF05** | O sistema deve **gerar respostas** baseadas exclusivamente no conteúdo dos documentos, utilizando um LLM. |
| **RF06** | O sistema deve **exibir as fontes** (nome do documento, página, trecho) utilizadas para compor cada resposta. |
| **RF07** | O sistema deve informar ao usuário quando **não encontrar informação suficiente** nos documentos para responder. |
| **RF08** | O sistema deve permitir o **gerenciamento de documentos** (listar, visualizar e excluir documentos indexados). |
| **RF09** | O sistema deve exibir um **disclaimer** informando que não substitui a consulta com um profissional de saúde. |

---

## Requisitos Não Funcionais (RNF)

| ID | Requisito | Categoria |
|---|---|---|
| **RNF01** | As respostas do chat devem ser geradas em **no máximo 10 segundos**. | Desempenho |
| **RNF02** | O sistema deve suportar documentos PDF de **até 50 MB** por arquivo. | Capacidade |
| **RNF03** | O sistema deve estar **disponível 99,5% do tempo** (uptime). | Disponibilidade |
| **RNF04** | O sistema deve utilizar **temperatura 0 no LLM** para respostas determinísticas e confiáveis. | Confiabilidade |
| **RNF05** | O sistema **não deve inventar informações** que não estejam nos documentos (anti-alucinação). | Confiabilidade |
| **RNF06** | Os documentos e dados dos usuários devem ser **armazenados com criptografia** e acesso restrito. | Segurança |
| **RNF07** | O sistema deve ter uma **interface responsiva**, funcionando em desktop e dispositivos móveis. | Usabilidade |
| **RNF08** | O sistema deve ser **escalável horizontalmente**, suportando múltiplos usuários simultâneos. | Escalabilidade |
| **RNF09** | O código deve seguir padrões de **clean code** e ser modularizado para facilitar manutenção. | Manutenibilidade |
| **RNF10** | O sistema deve funcionar com **modelos locais (Ollama)** como alternativa a APIs pagas, reduzindo custos e dependência externa. | Portabilidade |
| **RNF11** | O sistema deve registrar **logs de todas as interações** para auditoria e melhoria contínua. | Auditabilidade |
| **RNF12** | O sistema deve ter observalidade no sistema de armazenamento para identificar a capacidade máxima de memória e também a disponiblidade do LLM | Observabilidade |
