
from types import SimpleNamespace

from src.graph import workflow


def test_sqlite_human_review_survives_connection_reopen(
    tmp_path,
    monkeypatch,
):
    database_path = str(tmp_path / "human_review.db")

    settings = SimpleNamespace(
        database_path=database_path,
        quality_threshold=80,
        max_revisions=2,
    )

    monkeypatch.setattr(
        workflow,
        "get_settings",
        lambda: settings,
    )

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
            "feedback": [
                "Next action is not sufficiently clear."
            ],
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

    thread_id = "SQLITE-HUMAN-REVIEW-001"

    # Start the workflow.
    paused_result = workflow.run_workflow(
        complaint="مبلغ از حسابم کم شده اما سفارش ثبت نشده است.",
        customer_id="CUST-001",
        thread_id=thread_id,
    )

    # Confirm that the workflow paused.
    assert paused_result["status"] == "needs_human_review"
    assert paused_result["approved"] is False
    assert paused_result.get("__interrupt__")

    interrupt_payload = paused_result["__interrupt__"][0].value

    assert interrupt_payload["event"] == "human_review_required"
    assert interrupt_payload["quality_score"] == 50

    # run_workflow has already closed its SQLite connection.
    # resume_workflow must reopen the same database and resume
    # the exact checkpoint using the same thread_id.
    resumed_result = workflow.resume_workflow(
        thread_id=thread_id,
        decision="approve",
        feedback="Reviewed by an authorized human operator.",
    )

    assert resumed_result["status"] == "approved"
    assert resumed_result["approved"] is True
    assert resumed_result["human_decision"] == "approve"
    assert resumed_result["human_feedback"] == (
        "Reviewed by an authorized human operator."
    )

    assert resumed_result["customer_id"] == "CUST-001"
    assert resumed_result["draft"] == (
        "پاسخ آزمایشی برای بررسی اپراتور"
    )

    assert resumed_result["revision_count"] == 2

    assert resumed_result["history"][-1]["step"] == "human_review"
