
from dataclasses import dataclass

from langchain_core.messages import HumanMessage, SystemMessage

from src.ai.client import create_llm
from src.ai.prompts import (
    SYSTEM_PROMPT,
    build_draft_prompt,
)
from src.core.config import Settings, get_settings


@dataclass
class DraftResult:
    """Result returned by the draft generator."""

    draft: str
    model_error: str | None
    provider: str


def create_offline_draft(complaint: str) -> str:
    """
    Generate a deterministic template-based response.
    """

    return (
        "مشتری گرامی،\n"
        "از اینکه با چنین مشکلی مواجه شده‌اید، "
        "صمیمانه عذرخواهی می‌کنیم و نگرانی شما را درک می‌کنیم.\n\n"
        f"موضوع اعلام‌شده شما: {complaint}\n\n"
        "برای بررسی دقیق‌تر، لطفاً اطلاعات غیرحساس و "
        "مرتبط با درخواست خود، مانند شماره سفارش یا "
        "کد پیگیری را ارسال کنید. پس از دریافت اطلاعات، "
        "موضوع از طریق واحد پشتیبانی بررسی خواهد شد.\n\n"
        "می‌توانید از طریق همین گفت‌وگو وضعیت درخواست "
        "خود را پیگیری کنید. پس از بررسی اطلاعات، "
        "نتیجه و مراحل بعدی به شما اطلاع داده خواهد شد.\n\n"
        "از صبوری و همراهی شما سپاسگزاریم."
    )


def extract_text(response) -> str:
    """
    Extract plain text from a LangChain model response.
    """

    content = response.content

    if isinstance(content, str):
        return content.strip()

    if isinstance(content, list):
        text_parts = []

        for block in content:
            if isinstance(block, str):
                text_parts.append(block)

            elif isinstance(block, dict):
                if block.get("type") == "text":
                    text_parts.append(block.get("text", ""))

        return "\n".join(text_parts).strip()

    return ""


def generate_draft(
    complaint: str,
    offline: bool = False,
    settings: Settings | None = None,
) -> DraftResult:
    """
    Generate an initial customer support response.

    The workflow remains operational if the model fails.
    """

    complaint = complaint.strip()

    if not complaint:
        raise ValueError("Complaint cannot be empty.")

    if offline:
        return DraftResult(
            draft=create_offline_draft(complaint),
            model_error=None,
            provider="offline",
        )

    if settings is None:
        settings = get_settings()

    try:
        llm = create_llm(settings)

        messages = [
            SystemMessage(content=SYSTEM_PROMPT),
            HumanMessage(
                content=build_draft_prompt(complaint)
            ),
        ]

        response = llm.invoke(messages)

        draft = extract_text(response)

        if not draft:
            raise ValueError(
                "The model returned an empty response."
            )

        return DraftResult(
            draft=draft,
            model_error=None,
            provider="openrouter",
        )

    except Exception as exc:
        fallback = create_offline_draft(complaint)

        return DraftResult(
            draft=fallback,
            model_error=(
                f"{type(exc).__name__}: {exc}"
            ),
            provider="offline_fallback",
        )
