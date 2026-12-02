
from langchain_openai import ChatOpenAI

from src.core.config import Settings, get_settings


def create_llm(
    settings: Settings | None = None,
) -> ChatOpenAI:
    """
    Create an OpenRouter-compatible chat model client.
    """

    if settings is None:
        settings = get_settings()

    if not settings.openrouter_api_key:
        raise ValueError(
            "OPENROUTER_API_KEY is not configured."
        )

    if not settings.openrouter_model:
        raise ValueError(
            "OPENROUTER_MODEL is not configured."
        )

    return ChatOpenAI(
        model=settings.openrouter_model,
        api_key=settings.openrouter_api_key,
        base_url=settings.openrouter_base_url,
        temperature=0.3,
        timeout=settings.request_timeout,
        max_retries=1,
    )
