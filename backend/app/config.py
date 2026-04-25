from pydantic_settings import BaseSettings
from typing import Optional, List


class Settings(BaseSettings):
    """Application settings loaded from environment variables"""
    
    # Backend Config
    backend_host: str = "0.0.0.0"
    backend_port: int = 8000
    debug: bool = False
    environment: str = "development"
    
    # Database
    database_url: str = "postgresql://user:password@localhost/chatbot_db"
    database_pool_size: int = 20
    database_max_overflow: int = 10
    
    # Security
    secret_key: str = "your-secret-key-change-in-production"
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    auth_enabled: bool = False
    
    # OpenAI
    openai_api_key: Optional[str] = None
    openai_model: str = "gpt-4o"
    openai_embedding_model: str = "text-embedding-3-small"
    openai_temperature: float = 0.0
    
    # Ollama
    ollama_base_url: str = "http://ollama:11434"
    ollama_model: str = "llama3.2:1b"
    ollama_embedding_model: str = "nomic-embed-text"
    use_ollama: bool = True

    # Embeddings
    # auto -> OpenAI if key, else Ollama, else hash fallback (no semantics)
    embedding_provider: str = "auto"  # auto | openai | ollama | hash
    embedding_version: str = "v1"  # bump to force re-index after provider/model change
    hash_embedding_dim: int = 256
    embedding_cache_size: int = 2048

    # OCR (fallback for scanned PDFs)
    enable_ocr: bool = True
    ocr_language: str = "por+eng"

    # Retrieval quality (Phase 2)
    hybrid_alpha: float = 0.65  # weight for vector score in hybrid score
    query_rewrite_enabled: bool = True
    strict_mode_default: bool = False
    reranker_enabled: bool = False
    reranker_model: str = "BAAI/bge-reranker-base"

    # LangGraph orchestration (Phase 4, optional)
    use_langgraph: bool = False

    # API runtime limits (Phase 5)
    chat_rate_limit_per_minute: int = 30
    upload_rate_limit_per_minute: int = 10
    
    # ChromaDB
    chromadb_storage_path: str = "./chroma_data"
    chromadb_host: str = "chroma"
    chromadb_port: int = 8000
    chromadb_use_remote: bool = False
    
    # File Upload
    upload_directory: str = "./uploads"
    max_file_size_mb: int = 50
    allowed_extensions: List[str] = ["pdf"]
    
    # Logging
    log_level: str = "INFO"
    log_format: str = "json"
    
    # CORS - Secure by default
    # For development: Allow localhost
    # For production: Set explicitly to your domain
    cors_origins: List[str] = [
        "http://localhost:8501",      # Development: Streamlit
        "http://127.0.0.1:8501",      # Development: Streamlit loopback
        "http://localhost:8000",      # Development: API docs
        "http://127.0.0.1:8000",      # Development: API docs loopback
    ]
    
    # Only allow specific HTTP methods (more secure than "*")
    cors_methods: List[str] = [
        "GET",
        "POST",
        "PUT",
        "DELETE",
        "OPTIONS"
    ]
    
    # Only allow specific headers (more secure than "*")
    cors_headers: List[str] = [
        "Content-Type",
        "Authorization",
        "Accept",
        "Origin",
        "X-Requested-With",
    ]
    
    cors_credentials: bool = True
    cors_max_age: int = 600  # 10 minutes cache
    
    # RAG Settings
    chunk_size: int = 800
    chunk_overlap: int = 120
    retrieval_top_k: int = 5
    min_similarity_score: float = 0.5
    
    class Config:
        env_file = ".env"
        case_sensitive = False
        extra = "ignore"
        
    def get_cors_origins(self) -> List[str]:
        """
        Get CORS origins based on environment.
        
        In production, set CORS_ORIGINS in .env with your actual domains.
        Example: CORS_ORIGINS=["https://app.example.com", "https://www.example.com"]
        """
        if self.environment == "production":
            # In production, require explicit configuration
            if not self.cors_origins or self.cors_origins == self.__class__.model_fields["cors_origins"].default:
                # Fallback to secure defaults
                logger_warning = (
                    "WARNING: CORS_ORIGINS not configured for production. "
                    "Set CORS_ORIGINS environment variable with your domain."
                )
                print(f"⚠️  {logger_warning}")
                return []
        
        return self.cors_origins

    def has_external_llm(self) -> bool:
        """Return whether any non-Ollama LLM provider is configured."""
        external_keys = [
            self.openai_api_key,
        ]
        return any(bool(value) for value in external_keys)


# Create singleton settings instance
settings = Settings()
