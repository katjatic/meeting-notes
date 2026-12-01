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
    # Model ids change often, so they are settings. Check them against the provider consoles.
    groq_model: str = "openai/gpt-oss-20b"
    # "low", "medium" or "high" for the gpt-oss models. "low" keeps long notes under 2 seconds
    # (measured: about 1.5 s with low, about 2.7 s with the default). Set it to empty for a
    # model that does not support it.
    groq_reasoning_effort: str = "low"
    google_model: str = "gemini-3.5-flash-lite"

    model_config = SettingsConfigDict(env_file=PROJECT_ROOT / ".env", extra="ignore")


@lru_cache
def get_settings() -> Settings:
    return Settings()
