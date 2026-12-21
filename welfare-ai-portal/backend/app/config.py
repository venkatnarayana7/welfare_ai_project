"""Settings, read from environment variables / backend/.env (DRD s8: secret management)."""

from functools import lru_cache

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

DEV_SECRET = "dev-only-insecure-secret-change-me-before-any-deploy"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=(".env", "../.env"), extra="ignore")  # backend/.env, then the repo-root .env

    app_env: str = "development"
    database_url: str = "postgresql+psycopg://welfare:welfare@127.0.0.1:5432/welfare"
    redis_url: str = "redis://127.0.0.1:6379/0"
    jwt_secret: str = DEV_SECRET
    jwt_expire_minutes: int = 60
    cors_origins: str = "http://localhost:3000"
    admin_email: str = ""
    admin_password: str = ""
    embedding_dim: int = 384
    # "sentence-transformers" = the real model; "hash" = offline lexical stand-in for tests (never for answers)
    embedding_provider: str = "sentence-transformers"
    embedding_model: str = "intfloat/multilingual-e5-small"
    # Weak-evidence guard (DRD s6.2): a passage whose cosine similarity to the question is below the threshold is
    # not shown as evidence. Calibrated on the gold set with multilingual-e5-small (data/eval/RESULTS.md): English
    # answerable questions score 0.84-0.92, out-of-scope up to 0.85; Telugu scores run lower (answerable 0.78-0.85),
    # so Telugu only gets a floor that removes obvious nonsense. Re-calibrate whenever the embedding model changes.
    retrieval_min_similarity_en: float = 0.84
    retrieval_min_similarity_te: float = 0.75
    rate_limit_per_minute: int = 30
    # Answer-writing model (roadmap phase 5, Arch M12). Groq serves open models over an OpenAI-compatible API.
    # The key lives only in .env / the environment, never in code or git. Empty key = no LLM: the chat shows cited passages.
    groq_api_key: str = ""
    groq_model: str = "openai/gpt-oss-120b"
    # Each Groq model has its OWN 8,000 tokens/minute bucket on the free tier, so a second model doubles the headroom.
    groq_fallback_model: str = "openai/gpt-oss-20b"
    groq_base_url: str = "https://api.groq.com/openai/v1"
    llm_timeout_seconds: float = 30.0
    llm_max_tokens: int = 500  # includes the model's short hidden reasoning; answers are <= ~120 words
    # Original source files + parsed text (stand-in for S3-compatible object storage, DRD s3).
    # "../storage" = <repo>/storage when run from backend/; docker-compose sets /srv/storage.
    storage_dir: str = "../storage"
    max_upload_mb: int = 25

    @model_validator(mode="after")
    def _secret_must_be_set_outside_dev(self) -> "Settings":
        if self.app_env != "development" and self.jwt_secret == DEV_SECRET:
            raise ValueError("JWT_SECRET must be set when APP_ENV is not 'development'")
        if self.app_env == "production" and len(self.jwt_secret.strip()) < 32:
            raise ValueError("Set a random JWT_SECRET of at least 32 characters")
        if self.app_env == "production" and (bool(self.admin_email) != bool(self.admin_password) or (self.admin_password and len(self.admin_password) < 12)):
            raise ValueError("Configure both administrator fields with a password of at least 12 characters, or neither")
        return self

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
