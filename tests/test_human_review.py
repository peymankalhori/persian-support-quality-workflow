
import pytest

from langgraph.checkpoint.memory import MemorySaver
from langgraph.types import Command

from src.graph import workflow
from src.graph.state import create_initial_state


def build_paused_workflow(monkeypatch):
    """Build a workflow that always requires human review."""

    def fake_draft(state):
        return {
            "draft": "پاسخ آزمایشی برای بررسی اپراتور",
            "revision_count": 2,
            "model_error": None,
            "history": [
                {
                    "step": "draft",
                    "message": "Test draft generated.",
                }
            ],
        }

    def fake_critique(state):
        return {
            "score": 50,
            "feedback": ["Next action is not sufficiently clear."],
            "history": [
                {
                    "step": "critique",
                    "message": "Score: 50",
                }
            ],
        }

    def fake_revise(state):
        raise AssertionError(
            "Revision should not run after maximum revisions."
        )

    def fake_finalize(state):
        return {
            "approved": False,
            "status": "needs_human_review",
            "history": [
                {
                    "step": "finalize",
                    "message": "Human review required.",
                }
            ],
        }

    monkeypatch.setattr(workflow, "draft_node", fake_draft)
    monkeypatch.setattr(workflow, "critique_node", fake_critique)
    monkeypatch.setattr(workflow, "revise_node", fake_revise)
    monkeypatch.setattr(workflow, "finalize_node", fake_finalize)

    checkpointer = MemorySaver()
    app = workflow.build_workflow(checkpointer=checkpointer)

    return app


@pytest.mark.parametrize(
    ("decision", "expected_status", "expected_approved"),
    [
        ("approve", "approved", True),
        ("reject", "rejected", False),
    ],
)
def test_human_review_can_resume_workflow(
    monkeypatch,
    decision,
    expected_status,
    expected_approved,
):
    app = build_paused_workflow(monkeypatch)

    thread_id = f"human-review-{decision}"

    config = {
        "configurable": {
            "thread_id": thread_id,
        },
        "recursion_limit": 20,
    }

    initial_state = create_initial_state(
        complaint="مبلغ از حسابم کم شده اما سفارش ثبت نشده است.",
        customer_id="CUST-001",
    )

    # First invocation pauses at the human review node.
    paused_result = app.invoke(
        initial_state,
        config=config,
    )

    assert paused_result["status"] == "needs_human_review"
    assert paused_result["approved"] is False
    assert paused_result.get("__interrupt__")

    interrupt_payload = paused_result["__interrupt__"][0].value

    assert interrupt_payload["event"] == "human_review_required"
    assert interrupt_payload["customer_id"] == "CUST-001"
    assert interrupt_payload["quality_score"] == 50
    assert interrupt_payload["draft"] == (
        "پاسخ آزمایشی برای بررسی اپراتور"
    )

    # Resume the same workflow using the same thread ID.
    resumed_result = app.invoke(
        Command(
            resume={
                "decision": decision,
                "feedback": "Human reviewer checked the response.",
            }
        ),
        config=config,
    )

    assert resumed_result["status"] == expected_status
    assert resumed_result["approved"] is expected_approved
    assert resumed_result["human_decision"] == decision
    assert resumed_result["human_feedback"] == (
        "Human reviewer checked the response."
    )

    history_steps = [
        event["step"]
        for event in resumed_result["history"]
    ]

    assert "human_review" in history_steps


def test_human_review_rejects_invalid_decision():
    from src.graph.nodes import human_review_node

    state = {
        "customer_id": "CUST-001",
        "complaint": "Test complaint",
        "draft": "Test draft",
        "score": 50,
        "feedback": [],
        "revision_count": 2,
    }

    # An invalid resume value must be rejected.
    from langgraph.checkpoint.memory import MemorySaver

    app_builder = workflow.build_workflow(
        checkpointer=MemorySaver()
    )

    # Validate the node's input handling through a mocked interrupt.
    from unittest.mock import patch

    with patch(
        "src.graph.nodes.interrupt",
        return_value={"decision": "maybe"},
    ):
        with pytest.raises(ValueError, match="Human decision"):
            human_review_node(state)
