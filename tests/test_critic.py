
import pytest

from src.ai.critic import (
    evaluate_draft,
    normalize_persian,
)


GOOD_RESPONSE = """
مشتری گرامی،

از اینکه با چنین مشکلی مواجه شده‌اید، صمیمانه عذرخواهی می‌کنیم
و نگرانی شما را درک می‌کنیم.

لطفاً شماره سفارش خود را ارسال کنید تا موضوع توسط واحد پشتیبانی
بررسی شود.

می‌توانید از طریق همین گفت‌وگو وضعیت درخواست خود را پیگیری کنید.

از صبوری و همراهی شما سپاسگزاریم.
"""


def test_good_response_gets_full_score():
    result = evaluate_draft(GOOD_RESPONSE)

    assert result.score == 100
    assert result.passed is True
    assert result.feedback == []


def test_response_without_action_never_gets_full_score():
    response = """
    مشتری گرامی،

    بابت مشکل پیش‌آمده صمیمانه عذرخواهی می‌کنیم.
    نگرانی شما را درک می‌کنیم.

    می‌توانید از طریق همین گفت‌وگو پیگیری کنید.
    از صبوری شما سپاسگزاریم.
    """

    result = evaluate_draft(response)

    assert result.criteria["next_action"].passed is False
    assert result.score <= 75
    assert result.score < 100


def test_missing_apology_is_detected():
    response = """
    مشتری گرامی،
    نگرانی شما را درک می‌کنیم.
    لطفاً شماره سفارش خود را ارسال کنید.
    از طریق همین گفت‌وگو پیگیری کنید.
    """

    result = evaluate_draft(response)

    assert result.criteria["clear_apology"].passed is False
    assert result.score <= 85


def test_missing_followup_is_detected():
    response = """
    مشتری گرامی،
    بابت مشکل پیش‌آمده عذرخواهی می‌کنیم.
    لطفاً شماره سفارش را ارسال کنید تا بررسی شود.
    """

    result = evaluate_draft(response)

    assert result.criteria["followup"].passed is False


def test_unsafe_promise_is_detected():
    response = """
    مشتری گرامی،
    بابت مشکل پیش‌آمده عذرخواهی می‌کنیم.
    لطفاً شماره سفارش را ارسال کنید.
    مبلغ شما حتماً تا 24 ساعت آینده برمی‌گردد.
    از طریق همین گفت‌وگو پیگیری کنید.
    """

    result = evaluate_draft(response)

    assert result.criteria["authorized_promises"].passed is False
    assert result.criteria["authorized_promises"].score == 0


def test_unsupported_guarantee_is_detected():
    response = """
    مشتری گرامی،
    بابت مشکل پیش‌آمده عذرخواهی می‌کنیم.
    مشکل شما را بررسی می‌کنیم.
    تضمین می‌کنیم که مشکل حل شود.
    از طریق همین گفت‌وگو پیگیری کنید.
    """

    result = evaluate_draft(response)

    assert result.criteria["authorized_promises"].passed is False


def test_short_response_fails_length_criterion():
    result = evaluate_draft("سلام، عذرخواهی می‌کنیم.")

    assert result.criteria["appropriate_length"].passed is False


def test_empty_response_gets_zero_score():
    result = evaluate_draft("")

    assert result.score == 0
    assert result.passed is False
    assert len(result.feedback) == 6


def test_persian_character_normalization():
    normalized = normalize_persian(
        "مشتري گرامي و عذرخواهي"
    )

    assert "ی" in normalized
    assert "ي" not in normalized


def test_score_never_exceeds_100():
    result = evaluate_draft(GOOD_RESPONSE)

    assert 0 <= result.score <= 100


def test_invalid_input_type_raises_error():
    with pytest.raises(TypeError):
        evaluate_draft(None)
