"""
RAG Service for handling document retrieval and response generation
"""
import logging
import hashlib
import math
import re
from typing import List, Optional
import chromadb
import requests

from openai import OpenAI

from app.config import settings
from app.models.schemas import SourceReference

logger = logging.getLogger(__name__)


class RAGService:
    """
    Handles Retrieval-Augmented Generation (RAG) pipeline:
    1. Document embedding and storage
    2. Semantic search in vector database
    3. LLM prompt formatting with context
    4. Response generation
    """
    
    def __init__(self):
        """Initialize RAG service with vector DB and LLM connections."""
        self.embedding_dim = 256
        self.collection_name = "chatbot_documents"
        self.client = None
        self.collection = None
        try:
            self.client = chromadb.HttpClient(
                host=settings.chromadb_host,
                port=settings.chromadb_port,
            )
            self.collection = self.client.get_or_create_collection(name=self.collection_name)
        except Exception as exc:
            logger.warning("ChromaDB client unavailable, using DB-only fallback: %s", exc)
        self.openai_client = OpenAI(api_key=settings.openai_api_key) if settings.openai_api_key else None

    def _hash_embedding(self, text: str) -> List[float]:
        """Create a deterministic local embedding when external embedding providers are unavailable."""
        vector = [0.0] * self.embedding_dim
        tokens = (text or "").lower().split()
        if not tokens:
            return vector

        for token in tokens:
            digest = hashlib.sha256(token.encode("utf-8")).digest()
            idx = int.from_bytes(digest[:4], "big") % self.embedding_dim
            sign = 1.0 if digest[4] % 2 == 0 else -1.0
            vector[idx] += sign

        norm = math.sqrt(sum(v * v for v in vector)) or 1.0
        return [v / norm for v in vector]

    def _build_prompt(self, query: str, context: List[str]) -> str:
        if not context:
            return (
                "Você é um assistente de vigilância em saúde. "
                "Não há contexto documental indexado para responder esta pergunta. "
                "Informe claramente que não encontrou evidência nos documentos.\n\n"
                f"Pergunta: {query}"
            )

        formatted_context = "\n\n".join(f"Trecho {idx + 1}: {chunk}" for idx, chunk in enumerate(context))
        return (
            "Você é um assistente de vigilância em saúde estritamente orientado por evidências. "
            "Use SOMENTE o contexto fornecido; não use conhecimento externo, suposições ou inferências clínicas não explícitas no texto. "
            "Se faltar evidência para qualquer parte da pergunta, responda exatamente: 'Evidência insuficiente nos trechos recuperados para esta parte da pergunta.' "
            "NÃO escreva parágrafos livres. Produza somente tópicos no formato exato abaixo.\n\n"
            "Formato obrigatório de CADA tópico:\n"
            "- <afirmação objetiva> | Evidência: \"<citação literal curta do contexto>\"\n\n"
            "Regras obrigatórias:\n"
            "- Gere entre 1 e 5 tópicos.\n"
            "- Cada tópico deve conter citação literal entre aspas.\n"
            "- A citação precisa existir textualmente no contexto.\n"
            "- A afirmação deve ser explicativa e NÃO pode ser genérica como 'Informação extraída do documento'.\n"
            "- Se não houver evidência literal suficiente, retorne apenas a frase de evidência insuficiente.\n\n"
            f"Contexto:\n{formatted_context}\n\n"
            f"Pergunta: {query}"
        )

    def _normalize_text(self, text: str) -> str:
        return re.sub(r"\s+", " ", (text or "")).strip().lower()

    def _extract_literal_quotes(self, answer: str) -> List[str]:
        return re.findall(r'Evidência:\s*"([^"]+)"', answer)

    def _validate_strict_evidence_format(self, answer: str, context: List[str]) -> bool:
        if not answer or not context:
            return False

        lines = [line.strip() for line in answer.splitlines() if line.strip()]
        bullet_lines = [line for line in lines if line.startswith("- ")]
        if not bullet_lines:
            return False

        if len(bullet_lines) > 5:
            return False

        context_normalized = self._normalize_text("\n".join(context))
        pattern = re.compile(r'^-\s+.+\|\s*Evidência:\s*"[^"]+"\s*$')
        for line in bullet_lines:
            if not pattern.match(line):
                return False
            assertion = line.split("|", 1)[0].replace("-", "", 1).strip().lower()
            if not assertion or assertion in {
                "informação extraída do documento",
                "informacao extraída do documento",
                "informação extraida do documento",
                "informacao extraida do documento",
            }:
                return False
            quote_match = re.search(r'Evidência:\s*"([^"]+)"', line)
            if not quote_match:
                return False
            literal_quote = self._normalize_text(quote_match.group(1))
            if len(literal_quote) < 8:
                return False
            if literal_quote not in context_normalized:
                return False

        return True

    def _strict_fallback(self, query: str, context: List[str]) -> str:
        if not context:
            return "Evidência insuficiente nos trechos recuperados para esta parte da pergunta."

        sentences: List[str] = []
        for chunk in context:
            parts = re.split(r"[\n\.\!\?;]", chunk)
            for part in parts:
                cleaned = re.sub(r"\s+", " ", part).strip(" -\t")
                if len(cleaned) >= 25:
                    sentences.append(cleaned)

        query_tokens = set(self._tokenize_for_grounding(query))
        selected: List[str] = []
        for sentence in sentences:
            sentence_tokens = set(self._tokenize_for_grounding(sentence))
            if sentence_tokens.intersection(query_tokens):
                selected.append(sentence)
            if len(selected) >= 3:
                break

        if not selected:
            selected = sentences[:2]

        if not selected:
            return "Evidência insuficiente nos trechos recuperados para esta parte da pergunta."

        bullets = []
        for sentence in selected[:4]:
            quote = sentence[:180].strip()
            assertion = self._build_assertion_from_evidence(quote)
            bullets.append(f'- {assertion} | Evidência: "{quote}"')
        return "\n".join(bullets)

    def _build_assertion_from_evidence(self, evidence: str) -> str:
        """Generate a concise explanatory assertion grounded in a literal evidence snippet."""
        text = (evidence or "").lower()
        if "febre alta" in text and (">=" in text or "39" in text):
            return "O protocolo define febre alta como critério objetivo de triagem"
        if "sinais de alerta" in text:
            return "O protocolo lista sinais de alerta que exigem avaliação imediata"
        if "confus" in text or "convuls" in text or "desmaio" in text:
            return "Há sinais neurológicos de gravidade que indicam encaminhamento imediato"
        if "dificuldade respiratoria" in text or "falta de ar" in text or "dor toracica" in text:
            return "Sintomas respiratórios ou dor torácica são tratados como sinais de urgência"
        if "desidratacao" in text or "hipotens" in text or "oliguria" in text:
            return "Sinais de desidratação grave reforçam necessidade de atendimento urgente"
        if "populacoes de alto risco" in text or "lactentes" in text or "gestantes" in text or "imunossuprimidos" in text:
            return "O protocolo identifica grupos de alto risco para avaliação imediata"
        if "conduta inicial" in text or "aferir sinais vitais" in text or "saturacao" in text:
            return "A conduta inicial inclui avaliação clínica objetiva e monitorização"
        if "encaminhar para urgencia" in text or "encaminhar para emergencia" in text:
            return "Com sinais de alerta, o protocolo orienta encaminhamento para urgência/emergência"
        return "O trecho apresenta orientação clínica relevante para responder à pergunta"

    def _lexical_relevance_score(self, query: str, text: str) -> float:
        query_tokens = set(self._tokenize_for_grounding(query))
        text_tokens = set(self._tokenize_for_grounding(text))
        if not query_tokens or not text_tokens:
            return 0.0
        overlap = query_tokens.intersection(text_tokens)
        return len(overlap) / max(1, len(query_tokens))

    def _tokenize_for_grounding(self, text: str) -> List[str]:
        tokens = re.findall(r"[a-zA-Z0-9áéíóúãõâêôç]+", (text or "").lower())
        stopwords = {
            "a", "o", "e", "de", "do", "da", "dos", "das", "em", "no", "na", "nos", "nas",
            "um", "uma", "para", "por", "com", "que", "se", "ao", "aos", "as", "os", "ou",
            "mais", "menos", "como", "sobre", "sem", "sua", "seu", "são", "ser", "foi", "era",
        }
        return [token for token in tokens if len(token) > 2 and token not in stopwords]

    def _is_response_grounded(self, answer: str, context: List[str]) -> bool:
        if not answer or not context:
            return False

        context_tokens = set(self._tokenize_for_grounding("\n".join(context)))
        answer_tokens = set(self._tokenize_for_grounding(answer))
        if not answer_tokens:
            return False

        overlap = len(answer_tokens.intersection(context_tokens))
        grounding_ratio = overlap / max(1, len(answer_tokens))
        return grounding_ratio >= 0.25

    def _query_has_evidence_support(self, query: str, context: List[str]) -> bool:
        if not query or not context:
            return False

        query_tokens = set(self._tokenize_for_grounding(query))
        if not query_tokens:
            return False

        context_tokens = set(self._tokenize_for_grounding("\n".join(context)))
        overlap = query_tokens.intersection(context_tokens)
        coverage = len(overlap) / max(1, len(query_tokens))

        high_value_terms = {
            "febre",
            "alta",
            "sinais",
            "alerta",
            "confusao",
            "sonolencia",
            "desmaio",
            "convulsao",
            "respiratoria",
            "falta",
            "dor",
            "toracica",
            "rigidez",
            "nuca",
            "cefaleia",
            "vomitos",
            "desidratacao",
            "oliguria",
            "hipotensao",
            "tontura",
            "abdominal",
            "piora",
            "estado",
            "geral",
            "lactentes",
            "idosos",
            "gestantes",
            "imunossuprimidos",
            "oncologicos",
            "conduta",
            "hidratacao",
            "urgencia",
            "emergencia",
        }
        has_relevant_term = bool(query_tokens.intersection(high_value_terms) & context_tokens)

        return coverage >= 0.2 or has_relevant_term

    def _extractive_fallback(self, query: str, context: List[str]) -> str:
        """Build a grounded answer directly from retrieved context when no LLM is available."""
        if not context:
            return "Não encontrei evidência suficiente nos documentos indexados para responder com segurança."

        joined_context = "\n\n".join(context)
        normalized_query = query.lower()

        section_patterns = [
            ("conduta inicial", r"conduta inicial resumida:\s*(.*?)(?:\n\s*\n|\n[A-ZÁÉÍÓÚÃÕÇ][^\n]{0,80}:|\Z)"),
            ("sinais de alerta", r"sinais de alerta.*?:\s*(.*?)(?:\n\s*\n|\n[A-ZÁÉÍÓÚÃÕÇ][^\n]{0,80}:|\Z)"),
        ]

        for keyword, pattern in section_patterns:
            if keyword in normalized_query:
                match = re.search(pattern, joined_context, flags=re.IGNORECASE | re.DOTALL)
                if match:
                    section_text = match.group(1).strip()
                    lines = [line.strip(" -\t") for line in section_text.splitlines() if line.strip()]
                    bullet_lines = "\n".join(f"- {line}" for line in lines[:10])
                    return f"Com base nos documentos, a resposta é:\n\n{bullet_lines}" if bullet_lines else section_text

        for chunk in context:
            if any(word in chunk.lower() for word in normalized_query.split() if len(word) > 3):
                snippet = chunk.strip()
                snippet = re.sub(r"\s+", " ", snippet)
                return f"Com base nos documentos, encontrei este trecho relevante:\n\n{snippet[:800]}"

        snippet = re.sub(r"\s+", " ", context[0].strip())
        return f"Com base nos documentos, encontrei este trecho relevante:\n\n{snippet[:800]}"

    def _generate_with_ollama(self, prompt: str) -> str:
        response = requests.post(
            f"{settings.ollama_base_url}/api/generate",
            json={
                "model": settings.ollama_model,
                "prompt": prompt,
                "stream": False,
                "options": {"temperature": 0},
            },
            timeout=180,
        )
        response.raise_for_status()
        data = response.json()
        return data.get("response", "").strip()

    def _generate_with_openai(self, prompt: str) -> str:
        if not self.openai_client:
            return ""
        completion = self.openai_client.chat.completions.create(
            model=settings.openai_model,
            temperature=settings.openai_temperature,
            messages=[
                {"role": "system", "content": "Você responde com base em documentos de saúde."},
                {"role": "user", "content": prompt},
            ],
        )
        return (completion.choices[0].message.content or "").strip()
    
    async def embed_and_store_document(self, document_id: str, chunks: List[dict], document_name: str):
        """
        Generate embeddings for document chunks and store in ChromaDB.
        
        Args:
            document_id: Unique document identifier
            chunks: List of chunks with text and page metadata
        """
        if not chunks:
            return 0

        if self.collection is None:
            return 0

        ids: List[str] = []
        documents: List[str] = []
        metadatas: List[dict] = []
        embeddings: List[List[float]] = []

        for chunk in chunks:
            chunk_index = int(chunk["chunk_index"])
            chunk_text = chunk["text"]
            page_number = int(chunk.get("page_number", 1))

            ids.append(f"{document_id}:{chunk_index}")
            documents.append(chunk_text)
            metadatas.append(
                {
                    "document_id": document_id,
                    "document_name": document_name,
                    "chunk_index": chunk_index,
                    "page": page_number,
                }
            )
            embeddings.append(self._hash_embedding(chunk_text))

        self.collection.add(
            ids=ids,
            documents=documents,
            metadatas=metadatas,
            embeddings=embeddings,
        )
        return len(ids)
    
    async def retrieve_relevant_context(self, query: str, top_k: int = 5) -> List[SourceReference]:
        """
        Search for relevant document chunks given a user query.
        
        Args:
            query: User's question
            top_k: Number of top results to return
            
        Returns:
            List of relevant sources with snippets
        """
        query_embedding = self._hash_embedding(query)
        if self.collection is None:
            return []
        result = self.collection.query(
            query_embeddings=[query_embedding],
            n_results=max(top_k * 3, 8),
            include=["documents", "metadatas", "distances"],
        )

        documents = (result.get("documents") or [[]])[0]
        metadatas = (result.get("metadatas") or [[]])[0]
        distances = (result.get("distances") or [[]])[0]

        ranked_sources = []
        for doc_text, metadata, distance in zip(documents, metadatas, distances):
            snippet = str(doc_text)[:500]
            vector_score = max(0.0, min(1.0, 1.0 - float(distance)))
            lexical_score = self._lexical_relevance_score(query, snippet)
            blended_score = (0.65 * vector_score) + (0.35 * lexical_score)
            ranked_sources.append(
                (
                    blended_score,
                    SourceReference(
                        document_name=str(metadata.get("document_name", "Desconhecido")),
                        page=int(metadata.get("page", 1)),
                        text_snippet=snippet,
                        similarity_score=blended_score,
                    ),
                )
            )

        ranked_sources.sort(key=lambda item: item[0], reverse=True)

        sources: List[SourceReference] = []
        seen_snippets = set()
        for score, source in ranked_sources:
            normalized_snippet = self._normalize_text(source.text_snippet)
            if normalized_snippet in seen_snippets:
                continue
            if score < 0.08:
                continue
            if self._lexical_relevance_score(query, source.text_snippet) == 0 and score < 0.20:
                continue
            seen_snippets.add(normalized_snippet)
            sources.append(source)
            if len(sources) >= top_k:
                break

        return sources
    
    async def generate_response(self, query: str, context: List[str], use_ollama: bool = False) -> str:
        """
        Generate LLM response based on query and retrieved context.
        
        Args:
            query: User's question
            context: Retrieved document snippets
            use_ollama: Use local Ollama model instead of OpenAI
            
        Returns:
            Generated response (temperature=0 for deterministic output)
        """
        # Never generate without retrieved evidence or without textual coverage in the retrieved context.
        if not context or not self._query_has_evidence_support(query, context):
            return "Evidência insuficiente nos trechos recuperados para esta parte da pergunta."

        prompt = self._build_prompt(query, context)
        prefer_ollama = use_ollama or not bool(self.openai_client)

        if prefer_ollama:
            try:
                answer = self._generate_with_ollama(prompt)
                if (
                    answer
                    and self._is_response_grounded(answer, context)
                    and self._validate_strict_evidence_format(answer, context)
                ):
                    return answer
                if answer:
                    logger.warning("Discarded Ollama response due to non-grounded or invalid evidence format")
            except Exception as exc:
                logger.warning("Failed to generate with Ollama: %s", exc)

        if self.openai_client and not prefer_ollama:
            try:
                answer = self._generate_with_openai(prompt)
                if (
                    answer
                    and self._is_response_grounded(answer, context)
                    and self._validate_strict_evidence_format(answer, context)
                ):
                    return answer
                if answer:
                    logger.warning("Discarded OpenAI response due to non-grounded or invalid evidence format")
            except Exception as exc:
                logger.warning("Failed to generate with OpenAI: %s", exc)

            try:
                answer = self._generate_with_ollama(prompt)
                if (
                    answer
                    and self._is_response_grounded(answer, context)
                    and self._validate_strict_evidence_format(answer, context)
                ):
                    return answer
                if answer:
                    logger.warning("Discarded Ollama fallback response due to non-grounded or invalid evidence format")
            except Exception as exc:
                logger.warning("Failed to generate with Ollama fallback: %s", exc)

        strict_fallback = self._strict_fallback(query, context)
        if self._validate_strict_evidence_format(strict_fallback, context):
            return strict_fallback
        return "Evidência insuficiente nos trechos recuperados para esta parte da pergunta."


class DocumentService:
    """
    Handles document management:
    - Upload and validation
    - Text extraction
    - Chunking
    - Metadata storage
    """
    
    async def process_pdf(self, file_path: str) -> tuple[List[str], int]:
        """
        Extract text from PDF and split into chunks.
        
        Args:
            file_path: Path to PDF file
            
        Returns:
            Tuple of (chunks list, page count)
        """
        # TODO: Implement with PyMuPDF
        # 1. Open PDF
        # 2. Extract text per page
        # 3. Split into chunks (size=500, overlap=100)
        # 4. Return chunks and metadata
        pass
    
    async def validate_file(self, filename: str, file_size: int) -> bool:
        """Validate file format and size."""
        # TODO: Implement
        # Check: .pdf extension, size <= 50MB
        pass


class ConversationService:
    """
    Handles conversation management and history.
    """
    
    async def create_conversation(self, title: Optional[str] = None) -> str:
        """Create a new conversation."""
        # TODO: Implement
        pass
    
    async def add_message(self, conversation_id: str, role: str, content: str, sources: Optional[List[SourceReference]] = None):
        """Add a message to conversation history."""
        # TODO: Implement
        pass
    
    async def get_conversation_history(self, conversation_id: str) -> List[dict]:
        """Retrieve full conversation history."""
        # TODO: Implement
        pass
