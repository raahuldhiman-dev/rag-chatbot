from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    # Sessions + encryption (used for signing cookies and encrypting user API keys)
    secret_key: str = "dev-secret-change-me"

    # OAuth providers
    google_client_id: str = ""
    google_client_secret: str = ""
    github_client_id: str = ""
    github_client_secret: str = ""
    oauth_redirect_base: str = ""

    # Service-level embeddings key (used for all tenants). Optional.
    openai_api_key: str = ""
    embedding_model: str = "text-embedding-3-small"

    # Data
    chroma_path: str = "data/chroma"
    uploads_dir: str = "data/uploads"
    database_url: str = "sqlite:///./data/app.db"
    max_upload_mb: int = 20

    # Ingestion / retrieval defaults
    chunk_size: int = 800
    chunk_overlap: int = 150
    top_k: int = 4
    max_history_turns: int = 6

    # Hardening
    llm_timeout_seconds: int = 60
    max_question_chars: int = 4000
    max_filename_chars: int = 255

    # LLM-suggested questions after upload
    suggested_questions_count: int = 4
    suggestion_timeout_seconds: int = 30

    # Automatic failover between the user's configured providers on quota errors
    failover_enabled: bool = True
    failover_quota_ttl_seconds: int = 120

    # Defaults applied to new users
    default_provider: str = "openai"
    default_temperature: float = 0.2

    @property
    def fernet_key(self) -> bytes:
        import base64
        import hashlib

        digest = hashlib.sha256(self.secret_key.encode()).digest()
        return base64.urlsafe_b64encode(digest)

    @property
    def redirect_base(self) -> str:
        return self.oauth_redirect_base.rstrip("/") if self.oauth_redirect_base else ""


settings = Settings()
