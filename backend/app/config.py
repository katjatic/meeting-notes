from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

# The .env file lives in the project root, one level above backend/.
PROJECT_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """Application settings, loaded from environment variables and .env."""

    groq_api_key: str = ""
    google_api_key: str = ""
    database_path: str = "./notes.db"
    log_dir: str = "./logs"
    # Hard timeout for a single LLM provider call.
    llm_timeout_seconds: float = 2.0

    model_config = SettingsConfigDict(env_file=PROJECT_ROOT / ".env", extra="ignore")


@lru_cache
def get_settings() -> Settings:
    return Settings()
