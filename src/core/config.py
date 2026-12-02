
import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv


PROJECT_ROOT = Path(__file__).resolve().parents[2]

load_dotenv(PROJECT_ROOT / ".env")


def read_setting(key: str, default: str = "") -> str:
    """Read Streamlit secrets first, then environment variables."""

    try:
        import streamlit as st

        value = st.secrets.get(key, None)
        if value is not None:
            return str(value).strip()
    except Exception:
        pass

    return os.getenv(key, default).strip()


@dataclass(frozen=True)
class Settings:
    """Application configuration."""

    openrouter_api_key: str
    openrouter_base_url: str
    openrouter_model: str
    database_path: str
    quality_threshold: int
    max_revisions: int
    request_timeout: int


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Load application settings."""

    settings = Settings(
        openrouter_api_key=read_setting("OPENROUTER_API_KEY"),
        openrouter_base_url=read_setting(
            "OPENROUTER_BASE_URL",
            "https://openrouter.ai/api/v1",
        ),
        openrouter_model=read_setting("OPENROUTER_MODEL"),
        database_path=read_setting(
            "DATABASE_PATH",
            "data/support_workflow.db",
        ),
        quality_threshold=int(
            read_setting("QUALITY_THRESHOLD", "90")
        ),
        max_revisions=int(
            read_setting("MAX_REVISIONS", "2")
        ),
        request_timeout=int(
            read_setting("REQUEST_TIMEOUT", "30")
        ),
    )

    validate_settings(settings)
    return settings


def validate_settings(settings: Settings) -> None:
    """Validate application configuration."""

    if not 0 <= settings.quality_threshold <= 100:
        raise ValueError(
            "QUALITY_THRESHOLD must be between 0 and 100."
        )

    if settings.max_revisions < 0:
        raise ValueError(
            "MAX_REVISIONS cannot be negative."
        )

    if settings.request_timeout <= 0:
        raise ValueError(
            "REQUEST_TIMEOUT must be greater than zero."
        )

    if not settings.openrouter_base_url.startswith("https://"):
        raise ValueError(
            "OPENROUTER_BASE_URL must use HTTPS."
        )

    if not settings.database_path:
        raise ValueError(
            "DATABASE_PATH cannot be empty."
        )
