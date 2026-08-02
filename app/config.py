from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    openai_api_key: str = ""
    embedding_model: str = "text-embedding-3-small"
    llm_model: str = "gpt-4o-mini"
    llm_temperature: float = 0.2
    chunk_size: int = 800
    chunk_overlap: int = 150
    top_k: int = 4
    max_history_turns: int = 6
    chroma_path: str = "data/chroma"
    uploads_dir: str = "data/uploads"
    max_upload_mb: int = 20


settings = Settings()
