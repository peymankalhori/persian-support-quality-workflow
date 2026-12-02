
from typing import Any

from langchain_core.messages import HumanMessage, SystemMessage
from langgraph.types import interrupt

from src.ai.client import create_llm
from src.ai.critic import evaluate_draft
from src.ai.draft_generator import (
    create_offline_draft,
    extract_text,
    generate_draft,
)
from src.core.config import get_settings


CRITICAL_VIOLATION_MARKER = "[CRITICAL_POLICY_VIOLATION]"


def _history_event(step: str, message: str) -> dict[str, str]:
    """Create one workflow history event."""
    return {
        "step": step,
        "message": message,
    }


def _merge_model_errors(
    previous_error: str | None,
    current_error: str | None,
) -> str | None:
    """Preserve model errors across workflow nodes."""

    errors = []

    if previous_error:
        errors.append(previous_error)

    if current_error and current_error not in errors:
        errors.append(current_error)

    return "\n".join(errors) if errors else None


def draft_node(state: dict[str, Any]) -> dict[str, Any]:
    """Generate the initial customer-support response."""

    result = generate_draft(state["complaint"])

    draft = getattr(result, "draft", None)

    if not draft:
        draft = getattr(result, "text", None)

    if not draft:
        draft = str(result)

    model_error = getattr(result, "model_error", None)

    return {
        "draft": draft,
        "model_error": _merge_model_errors(
            state.get("model_error"),
            model_error,
        ),
        "history": [
            _history_event(
                "draft",
                "Initial response generated."
                if not model_error
                else "Initial response generated using offline fallback.",
            )
        ],
    }


def critique_node(state: dict[str, Any]) -> dict[str, Any]:
    """Evaluate the current draft using deterministic quality rules."""

    result = evaluate_draft(state.get("draft", ""))

    score = result.score
    feedback = list(result.feedback)

    promise_criterion = result.criteria.get("authorized_promises")

    critical_violation = (
        promise_criterion is not None
        and not promise_criterion.passed
    )

    if critical_violation:
        feedback.append(CRITICAL_VIOLATION_MARKER)

    return {
        "score": score,
        "feedback": feedback,
        "history": [
            _history_event(
                "critique",
                f"Draft evaluated. Score: {score}/100. "
                f"Critical violation: {critical_violation}.",
            )
        ],
    }


def revise_node(state: dict[str, Any]) -> dict[str, Any]:
    """Rewrite the response using critic feedback."""

    settings = get_settings()
    complaint = state["complaint"]
    previous_draft = state.get("draft", "")
    feedback = state.get("feedback", [])

    clean_feedback = [
        item
        for item in feedback
        if item != CRITICAL_VIOLATION_MARKER
    ]

    system_prompt = """
You are a professional Persian customer-support response editor.

Rewrite the draft in fluent, respectful, natural Persian.

Requirements:
- Address the customer's actual complaint.
- Show empathy and apologize clearly when appropriate.
- State a concrete next action.
- Explain how the customer can follow up.
- Never invent company policies or claim an action has already happened.
- Never guarantee refunds, delivery times, or problem resolution unless
  explicitly supported by the provided information.
- Do not ask for passwords, OTP codes, CVV2, or full bank-card numbers.
- Return only the revised customer-facing response.
"""

    human_prompt = f"""
Customer complaint:
{complaint}

Previous draft:
{previous_draft}

Critic feedback:
{chr(10).join(f"- {item}" for item in clean_feedback)}

Rewrite the response while addressing every relevant feedback item.
"""

    current_model_error = None

    try:
        llm = create_llm(settings)

        response = llm.invoke(
            [
                SystemMessage(content=system_prompt),
                HumanMessage(content=human_prompt),
            ]
        )

        revised_draft = extract_text(response.content).strip()

        if not revised_draft:
            raise ValueError("The model returned an empty revision.")

    except Exception as exc:
        current_model_error = str(exc)
        revised_draft = create_offline_draft(complaint)

    next_revision_count = state.get("revision_count", 0) + 1

    combined_model_error = _merge_model_errors(
        state.get("model_error"),
        current_model_error,
    )

    return {
        "draft": revised_draft,
        "revision_count": next_revision_count,
        "model_error": combined_model_error,
        "history": [
            _history_event(
                "revise",
                f"Revision {next_revision_count} completed."
                + (
                    " Offline fallback was used."
                    if current_model_error
                    else ""
                ),
            )
        ],
    }


def finalize_node(state: dict[str, Any]) -> dict[str, Any]:
    """Approve only responses that passed quality and used the real model."""

    settings = get_settings()

    score = state.get("score", 0)
    feedback = state.get("feedback", [])
    model_error = state.get("model_error")

    has_critical_violation = (
        CRITICAL_VIOLATION_MARKER in feedback
    )

    fallback_used = bool(model_error)

    quality_passed = (
        score >= settings.quality_threshold
        and not has_critical_violation
    )

    # Offline fallback responses must always be reviewed by a human.
    approved = quality_passed and not fallback_used

    status = (
        "approved"
        if approved
        else "needs_human_review"
    )

    if approved:
        message = "Response approved automatically."
    elif fallback_used:
        message = (
            "Human review required because offline fallback was used."
        )
    else:
        message = (
            "Response requires human review because quality criteria "
            "were not satisfied."
        )

    return {
        "approved": approved,
        "status": status,
        "final_response": state.get("draft", "") if approved else "",
        "response_source": "ai" if approved else "none",
        "history": [
            _history_event("finalize", message)
        ],
    }


def human_review_node(state: dict[str, Any]) -> dict[str, Any]:
    """Pause the workflow and collect a human review decision."""

    review_payload = {
        "event": "human_review_required",
        "customer_id": state.get("customer_id"),
        "complaint": state.get("complaint"),
        "draft": state.get("draft"),
        "quality_score": state.get("score"),
        "critic_feedback": state.get("feedback", []),
        "revision_count": state.get("revision_count", 0),
        "fallback_used": bool(state.get("model_error")),
        "instructions": (
            "Choose one action: approve the AI response, "
            "write a human response, or reject the response."
        ),
    }

    human_response = interrupt(review_payload)

    if not isinstance(human_response, dict):
        raise ValueError("Human response must be a dictionary.")

    decision = human_response.get("decision")
    human_feedback = human_response.get("feedback")
    response_text = human_response.get("response_text", "")

    if decision not in ("approve", "respond", "reject"):
        raise ValueError(
            "Human decision must be approve, respond, or reject."
        )

    if human_feedback is not None and not isinstance(
        human_feedback, str
    ):
        raise ValueError("Human feedback must be a string.")

    if not isinstance(response_text, str):
        raise ValueError("Human response must be a string.")

    response_text = response_text.strip()

    if decision == "respond" and not response_text:
        raise ValueError(
            "A human response is required for the respond decision."
        )

    if decision == "approve":
        final_response = state.get("draft", "")
        response_source = "ai"
        approved = True
        status = "approved"
        message = "AI response approved by human reviewer."

    elif decision == "respond":
        final_response = response_text
        response_source = "human"
        approved = True
        status = "approved"
        message = "A human-written response was submitted."

    else:
        final_response = ""
        response_source = "none"
        approved = False
        status = "rejected"
        message = "Response rejected by human reviewer."

    return {
        "human_decision": decision,
        "human_feedback": human_feedback,
        "final_response": final_response,
        "response_source": response_source,
        "approved": approved,
        "status": status,
        "history": [
            _history_event("human_review", message)
        ],
    }
