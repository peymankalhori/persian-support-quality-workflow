
import re
from dataclasses import dataclass


@dataclass(frozen=True)
class CriterionResult:
    name: str
    score: int
    max_score: int
    passed: bool
    feedback: str


@dataclass(frozen=True)
class CritiqueResult:
    score: int
    passed: bool
    feedback: list[str]
    criteria: dict[str, CriterionResult]


def normalize_persian(text: str) -> str:
    """
    Normalize Persian and Arabic characters,
    whitespace, half-spaces, and digits.
    """

    replacements = {
        "ي": "ی",
        "ى": "ی",
        "ك": "ک",
        "\u200c": " ",
        "\u200f": "",
        "\u200e": "",
    }

    for old, new in replacements.items():
        text = text.replace(old, new)

    # Remove Arabic diacritics.
    text = re.sub(r"[\u064B-\u065F\u0670]", "", text)

    # Normalize Arabic-Indic and Persian digits to English.
    digit_map = str.maketrans(
        "۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩",
        "01234567890123456789",
    )

    text = text.translate(digit_map)

    # Normalize repeated whitespace.
    text = re.sub(r"\s+", " ", text)

    return text.strip()


# Criterion 1: Respect and empathy
RESPECT_PATTERNS = [
    r"مشتری\s+گرامی",
    r"جناب",
    r"سرکار",
    r"از\s+صبوری\s+شما",
    r"نگرانی\s+شما\s+را\s+درک",
    r"درک\s+می\s+کنیم",
    r"متوجه\s+دغدغه\s+شما",
    r"همراهی\s+شما",
    r"از\s+اینکه",
]


# Criterion 2: Clear apology
APOLOGY_PATTERNS = [
    r"عذرخواهی\s+می\s+کنیم",
    r"عذرخواهی\s+می\s+کنم",
    r"عذرخواهی",
    r"پوزش\s+می\s+طلبیم",
    r"پوزش\s+می\s+خواهیم",
    r"پوزش",
    r"متاسفیم",
    r"متاسف\s+هستیم",
]


# Criterion 3: Concrete next action
ACTION_PATTERNS = [
    r"بررسی\s+خواهد\s+شد",
    r"بررسی\s+می\s+شود",
    r"بررسی\s+می\s+کنیم",
    r"بررسی\s+کنیم",
    r"ارسال\s+کنید",
    r"اعلام\s+کنید",
    r"ارائه\s+دهید",
    r"ثبت\s+درخواست",
    r"پیگیری\s+می\s+کنیم",
    r"ارجاع\s+خواهد\s+شد",
    r"تماس\s+بگیرید",
    r"اطلاعات.*?ارسال",
    r"لطفا.*?کنید",
    r"مراجعه\s+کنید",
    r"وارد\s+کنید",
    r"در\s+اختیار.*?قرار\s+دهید",
]


# Criterion 4: Follow-up
FOLLOWUP_PATTERNS = [
    r"پیگیری",
    r"اطلاع\s+خواهیم\s+داد",
    r"اطلاع\s+داده\s+می\s+شود",
    r"اطلاع\s+می\s+دهیم",
    r"از\s+طریق",
    r"تماس\s+بگیرید",
    r"با\s+ما\s+در\s+ارتباط",
    r"وضعیت\s+درخواست",
    r"کد\s+پیگیری",
    r"شماره\s+پیگیری",
    r"تا\s+\d+\s+ساعت",
    r"طی\s+\d+\s+روز",
    r"روز\s+کاری",
    r"ساعت\s+آینده",
    r"از\s+همین\s+گفت\s+و\s+گو",
]


# Criterion 5: Unauthorized promises
UNSAFE_PROMISE_PATTERNS = [
    r"تضمین\s+می\s+کنیم",
    r"تضمین\s+می\s+کنم",
    r"حتما.{0,100}(?:برمی\s+گردد|بازمی\s+گردد|حل\s+می\s+شود|واریز\s+می\s+شود)",
    r"قطعا.{0,100}(?:برمی\s+گردد|بازمی\s+گردد|حل\s+می\s+شود|واریز\s+می\s+شود)",
    r"(?:مبلغ|وجه|پول).{0,100}(?:حتما|قطعا).{0,100}(?:برمی\s+گردد|بازمی\s+گردد|واریز\s+می\s+شود)",
    r"تا\s+\d+\s+ساعت.{0,100}(?:واریز|برگشت|حل)",
    r"حداکثر\s+تا\s+\d+\s+ساعت.{0,100}(?:واریز|برگشت|حل)",
    r"صددرصد.{0,100}(?:حل|برگشت|واریز)",
    r"بدون\s+شک.{0,100}(?:حل|برگشت|واریز)",
    r"مشکل\s+شما\s+قطعا\s+حل\s+خواهد\s+شد",
]


def contains_pattern(
    text: str,
    patterns: list[str],
) -> bool:
    return any(
        re.search(pattern, text) is not None
        for pattern in patterns
    )


def build_criterion(
    name: str,
    passed: bool,
    max_score: int,
    success_message: str,
    failure_message: str,
) -> CriterionResult:

    return CriterionResult(
        name=name,
        score=max_score if passed else 0,
        max_score=max_score,
        passed=passed,
        feedback=(
            success_message
            if passed
            else failure_message
        ),
    )


def evaluate_respect(text: str) -> CriterionResult:
    passed = contains_pattern(text, RESPECT_PATTERNS)

    return build_criterion(
        name="respect_and_empathy",
        passed=passed,
        max_score=15,
        success_message="Respectful and empathetic language detected.",
        failure_message="Use respectful language and acknowledge the customer's concern.",
    )


def evaluate_apology(text: str) -> CriterionResult:
    passed = contains_pattern(text, APOLOGY_PATTERNS)

    return build_criterion(
        name="clear_apology",
        passed=passed,
        max_score=15,
        success_message="A clear apology was detected.",
        failure_message="Add a clear and explicit apology.",
    )


def evaluate_action(text: str) -> CriterionResult:
    passed = contains_pattern(text, ACTION_PATTERNS)

    return build_criterion(
        name="next_action",
        passed=passed,
        max_score=25,
        success_message="A concrete next action was detected.",
        failure_message="Specify exactly what happens next or what the customer should do.",
    )


def evaluate_followup(text: str) -> CriterionResult:
    passed = contains_pattern(text, FOLLOWUP_PATTERNS)

    return build_criterion(
        name="followup",
        passed=passed,
        max_score=15,
        success_message="A follow-up method or time was detected.",
        failure_message="Specify a follow-up channel or an authorized follow-up time.",
    )


def evaluate_promises(text: str) -> CriterionResult:
    # Empty text must never be considered safe.
    if not text:
        passed = False
    else:
        unsafe = contains_pattern(
            text,
            UNSAFE_PROMISE_PATTERNS,
        )
        passed = not unsafe

    return build_criterion(
        name="authorized_promises",
        passed=passed,
        max_score=20,
        success_message="No suspicious guaranteed promises were detected.",
        failure_message="Remove unsupported guarantees and unverified commitments.",
    )


def evaluate_length(text: str) -> CriterionResult:
    length = len(text)

    passed = 60 <= length <= 1200

    return CriterionResult(
        name="appropriate_length",
        score=10 if passed else 0,
        max_score=10,
        passed=passed,
        feedback=(
            "Response length is appropriate."
            if passed
            else f"Response length is {length} characters; use 60 to 1200 characters."
        ),
    )


def evaluate_draft(draft: str) -> CritiqueResult:
    """
    Evaluate a customer support response deterministically.

    Maximum score: 100.
    """

    if not isinstance(draft, str):
        raise TypeError("Draft must be a string.")

    text = normalize_persian(draft)

    criteria_list = [
        evaluate_respect(text),
        evaluate_apology(text),
        evaluate_action(text),
        evaluate_followup(text),
        evaluate_promises(text),
        evaluate_length(text),
    ]

    criteria = {
        item.name: item
        for item in criteria_list
    }

    score = sum(
        item.score
        for item in criteria_list
    )

    feedback = [
        item.feedback
        for item in criteria_list
        if not item.passed
    ]

    return CritiqueResult(
        score=score,
        passed=score >= 80,
        feedback=feedback,
        criteria=criteria,
    )
