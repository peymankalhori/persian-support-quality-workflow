
from types import SimpleNamespace

import pytest

from src.ai.draft_generator import (
    generate_draft,
    create_offline_draft,
)


def test_offline_draft_generation():
    complaint = "سه روز است مبلغ از حسابم کم شده اما سفارش ثبت نشده"

    result = generate_draft(
        complaint=complaint,
        offline=True,
    )

    assert result.provider == "offline"
    assert result.model_error is None
    assert result.draft != ""
    assert "عذرخواهی" in result.draft
    assert "پیگیری" in result.draft


def test_offline_draft_contains_complaint():
    complaint = "دوره آموزشی باز نمی‌شود"

    draft = create_offline_draft(complaint)

    assert complaint in draft


def test_empty_complaint_is_rejected():
    with pytest.raises(ValueError):
        generate_draft(
            complaint="   ",
            offline=True,
        )


def test_successful_openrouter_generation(monkeypatch):
    from src.ai import draft_generator

    class FakeLLM:
        def invoke(self, messages):
            return SimpleNamespace(
                content="مشتری گرامی، بابت مشکل پیش‌آمده عذرخواهی می‌کنیم."
            )

    monkeypatch.setattr(
        draft_generator,
        "create_llm",
        lambda settings: FakeLLM(),
    )

    result = generate_draft(
        complaint="مشکل در ثبت سفارش",
    )

    assert result.provider == "openrouter"
    assert result.model_error is None
    assert "عذرخواهی" in result.draft


def test_model_error_uses_fallback(monkeypatch):
    from src.ai import draft_generator

    def failing_llm(settings):
        raise RuntimeError("API connection failed")

    monkeypatch.setattr(
        draft_generator,
        "create_llm",
        failing_llm,
    )

    result = generate_draft(
        complaint="مشکل در پرداخت",
    )

    assert result.provider == "offline_fallback"
    assert result.model_error is not None
    assert "RuntimeError" in result.model_error
    assert result.draft != ""


def test_empty_model_response_uses_fallback(monkeypatch):
    from src.ai import draft_generator

    class EmptyLLM:
        def invoke(self, messages):
            return SimpleNamespace(content="   ")

    monkeypatch.setattr(
        draft_generator,
        "create_llm",
        lambda settings: EmptyLLM(),
    )

    result = generate_draft(
        complaint="مشکل در سفارش",
    )

    assert result.provider == "offline_fallback"
    assert result.model_error is not None
    assert result.draft != ""


def test_model_response_extracts_text_blocks(monkeypatch):
    from src.ai import draft_generator

    class BlockLLM:
        def invoke(self, messages):
            return SimpleNamespace(
                content=[
                    {"type": "text", "text": "سلام مشتری گرامی."},
                    {"type": "text", "text": "عذرخواهی می‌کنیم."},
                ]
            )

    monkeypatch.setattr(
        draft_generator,
        "create_llm",
        lambda settings: BlockLLM(),
    )

    result = generate_draft(
        complaint="مشکل در پرداخت",
    )

    assert result.provider == "openrouter"
    assert "سلام مشتری گرامی." in result.draft
    assert "عذرخواهی می‌کنیم." in result.draft
