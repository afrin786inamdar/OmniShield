from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="OMNI_", env_file=".env", extra="ignore")

    backend: str = "ollama"
    ollama_url: str = "http://127.0.0.1:11434"
    ollama_model: str = "llama3.2:3b"
    vault_ttl_seconds: int = 1800
    spacy_model: str = "en_core_web_lg"
    default_threshold: float = 0.5
    whisper_model: str = "base"  # or "small": more accurate, slower
    max_audio_seconds: int = 300
    # Per-type overrides, e.g. OMNI_THRESHOLDS='{"PERSON": 0.6}'
    thresholds: dict[str, float] = {}
    db_url: str = "sqlite:///./omnishield_audit.db"
    max_upload_bytes: int = 10 * 1024 * 1024
    max_text_chars: int = 200_000


settings = Settings()
