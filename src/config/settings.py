import os
try:
    from dotenv import load_dotenv
except Exception:  # pragma: no cover
    def load_dotenv() -> bool:  # type: ignore[override]
        return False

load_dotenv()


class Settings:
    qdrant_host: str = os.getenv("QDRANT_HOST", "localhost")
    qdrant_port: int = int(os.getenv("QDRANT_PORT", "6333"))
    qdrant_collection: str = os.getenv("QDRANT_COLLECTION", "intent_examples")
    postgres_host: str = os.getenv("POSTGRES_HOST", "localhost")
    postgres_port: int = int(os.getenv("POSTGRES_PORT", "5432"))
    postgres_db: str = os.getenv("POSTGRES_DB", "research")
    postgres_user: str = os.getenv("POSTGRES_USER", "research")
    postgres_password: str = os.getenv("POSTGRES_PASSWORD", "research")
    embedding_model: str = os.getenv("EMBEDDING_MODEL", "all-MiniLM-L6-v2")
    intent_top_k: int = int(os.getenv("INTENT_TOP_K", "5"))
    intent_score_threshold: float = float(os.getenv("INTENT_SCORE_THRESHOLD", "0.45"))
    default_deadline_ms: int = int(os.getenv("DEFAULT_DEADLINE_MS", "2200"))
    pipeline_mode: str = os.getenv("PIPELINE_MODE", "sync")
    openai_api_key: str = os.getenv("OPENAI_API_KEY", "")
    openai_model: str = os.getenv("OPENAI_MODEL", "gpt-4.1-mini")
    # Global default backend — used for any role that doesn't set its own.
    llm_backend: str = os.getenv("LLM_BACKEND", "openai")  # "openai" or "local"
    local_llm_host: str = os.getenv("LOCAL_LLM_HOST", "localhost")
    # Per-role backends — fall back to llm_backend when not explicitly set.
    llm_backend_sql: str = os.getenv("LLM_BACKEND_SQL", os.getenv("LLM_BACKEND", "openai"))
    llm_backend_skeleton: str = os.getenv("LLM_BACKEND_SKELETON", os.getenv("LLM_BACKEND", "openai"))
    # Role-specific local endpoints
    local_llm_sql_port: int = int(os.getenv("LOCAL_LLM_SQL_PORT", "11435"))
    local_llm_sql_model: str = os.getenv("LOCAL_LLM_SQL_MODEL", "sqlcoder:7b")
    local_llm_skeleton_port: int = int(os.getenv("LOCAL_LLM_SKELETON_PORT", "11436"))
    local_llm_skeleton_model: str = os.getenv("LOCAL_LLM_SKELETON_MODEL", "phi3.5")


settings = Settings()
