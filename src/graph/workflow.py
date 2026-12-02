
from typing import Any

from langgraph.graph import END, START, StateGraph
from langgraph.types import Command

from src.core.config import get_settings
from src.graph.nodes import (
    CRITICAL_VIOLATION_MARKER,
    critique_node,
    draft_node,
    finalize_node,
    human_review_node,
    revise_node,
)
from src.graph.persistence import open_checkpointer
from src.graph.state import SupportWorkflowState


def route_after_critique(state: SupportWorkflowState) -> str:
    """Choose the next workflow step based on quality."""

    settings = get_settings()

    score = state.get("score", 0)
    feedback = state.get("feedback", [])
    revision_count = state.get("revision_count", 0)

    has_critical_violation = (
        CRITICAL_VIOLATION_MARKER in feedback
    )

    quality_passed = (
        score >= settings.quality_threshold
        and not has_critical_violation
    )

    if quality_passed:
        return "finalize"

    if revision_count < settings.max_revisions:
        return "revise"

    return "finalize"


def route_after_finalize(state: SupportWorkflowState) -> str:
    """Route unsuccessful automatic decisions to human review."""

    if state.get("status") == "needs_human_review":
        return "human_review"

    return "end"


def build_workflow(checkpointer: Any | None = None):
    """Build and compile the support quality workflow."""

    builder = StateGraph(SupportWorkflowState)

    builder.add_node("draft", draft_node)
    builder.add_node("critique", critique_node)
    builder.add_node("revise", revise_node)
    builder.add_node("finalize", finalize_node)
    builder.add_node("human_review", human_review_node)

    builder.add_edge(START, "draft")
    builder.add_edge("draft", "critique")

    builder.add_conditional_edges(
        "critique",
        route_after_critique,
        {
            "revise": "revise",
            "finalize": "finalize",
        },
    )

    builder.add_edge("revise", "critique")

    builder.add_conditional_edges(
        "finalize",
        route_after_finalize,
        {
            "human_review": "human_review",
            "end": END,
        },
    )

    builder.add_edge("human_review", END)

    if checkpointer is None:
        from langgraph.checkpoint.memory import MemorySaver

        checkpointer = MemorySaver()

    return builder.compile(checkpointer=checkpointer)


def run_workflow(
    complaint: str,
    customer_id: str,
    thread_id: str,
) -> dict[str, Any]:
    """Start a new workflow using persistent SQLite storage."""

    from src.graph.state import create_initial_state

    if not isinstance(thread_id, str) or not thread_id.strip():
        raise ValueError("thread_id must be a non-empty string.")

    settings = get_settings()

    initial_state = create_initial_state(
        complaint=complaint,
        customer_id=customer_id,
    )

    config = {
        "configurable": {
            "thread_id": thread_id.strip(),
        },
        "recursion_limit": 20,
    }

    with open_checkpointer(settings.database_path) as checkpointer:
        app = build_workflow(checkpointer=checkpointer)
        result = app.invoke(initial_state, config=config)

    return result


def resume_workflow(
    thread_id: str,
    decision: str,
    feedback: str | None = None,
    response_text: str | None = None,
) -> dict[str, Any]:
    """Resume a paused workflow with a human decision."""

    if not isinstance(thread_id, str) or not thread_id.strip():
        raise ValueError("thread_id must be a non-empty string.")

    if decision not in ("approve", "respond", "reject"):
        raise ValueError(
            "Decision must be approve, respond, or reject."
        )

    if feedback is not None and not isinstance(feedback, str):
        raise ValueError("Feedback must be a string.")

    if response_text is not None and not isinstance(response_text, str):
        raise ValueError("Response text must be a string.")

    if decision == "respond" and not response_text.strip():
        raise ValueError("Human response cannot be empty.")

    settings = get_settings()

    config = {
        "configurable": {
            "thread_id": thread_id.strip(),
        },
        "recursion_limit": 20,
    }

    resume_payload = {
        "decision": decision,
        "feedback": feedback,
        "response_text": response_text or "",
    }

    with open_checkpointer(settings.database_path) as checkpointer:
        app = build_workflow(checkpointer=checkpointer)

        snapshot = app.get_state(config)

        if not snapshot.tasks or not any(
            task.interrupts for task in snapshot.tasks
        ):
            raise RuntimeError(
                "No pending human review interrupt exists for this thread."
            )

        result = app.invoke(
            Command(resume=resume_payload),
            config=config,
        )

    return result
