# 🏥 Chatbot de Vigilância em Saúde (RAG)

[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)
[![FastAPI](https://img.shields.io/badge/fastapi-0.109.0-green.svg)](https://fastapi.tiangolo.com/)
[![Streamlit](https://img.shields.io/badge/streamlit-1.28.1-red.svg)](https://streamlit.io/)
[![Docker](https://img.shields.io/badge/docker-compose-blue.svg)](https://www.docker.com/)

Um assistente inteligente de saúde baseado em **Retrieval-Augmented Generation (RAG)** que permite profissionais de saúde e cidadãos fazerem upload de documentos oficiais e receberem respostas baseadas exclusivamente nesse conteúdo.

---

## ✨ Recursos

- 📄 **Upload de Documentos**: Suporte para PDFs de até 50MB
- 🔍 **Busca Semântica**: Encontra trechos relevantes usando embeddings
- 🤖 **Resposta Inteligente**: Gera respostas baseadas em RAG com fontes citadas
- 💬 **Chat Interativo**: Interface user-friendly com histórico de conversas
- 🔒 **Segurança**: Criptografia, autenticação JWT (futuro), rate limiting
- 🦙 **LLM Flexível**: Suporta tanto OpenAI quanto Ollama (local)
- 📊 **Observabilidade**: Logs estruturados e métricas de performance
- ⚡ **Rápido**: Respostas em < 10 segundos
- 🐳 **Dockerizado**: Tudo pronto para rodar com `docker-compose up`

---

## 🚀 Quick Start (Docker)

```bash
chmod +x setup.sh
./setup.sh
```

Acesse:
- **Frontend**: http://localhost:8501
- **Backend**: http://localhost:8000
- **Docs**: http://localhost:8000/docs

---

## 📊 Diagramas & Documentação

- [📐 Diagramas de Arquitetura e Fluxos](docs/DIAGRAMS.md)
- [📘 Guia de Arquitetura](docs/ARCHITECTURE.md)
- [🔌 Especificação de APIs](docs/API.md)

---

## 📝 Próximos Passos

1. Subir a stack completa com `docker-compose up -d`.
2. Validar saúde da API em `http://localhost:8000/api/health`.
3. Acessar o frontend em `http://localhost:8501`.
4. Avançar para implementação dos endpoints de `documents` e `chat`.
