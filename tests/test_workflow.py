# tests/test_workflow.py

from src.graph.workflow import (
    build_workflow,
    route_after_critique,
)
from src.graph.state import create_initial_state


def make_state(
    score=90,
    feedback=None,
    revision_count=0,
):
    state = create_initial_state(
        complaint="مبلغ از حسابم کم شده اما سفارش ثبت نشده است.",
        customer_id="CUST-001",
    )
    state["score"] = score
    state["feedback"] = feedback or []
    state["revision_count"] = revision_count
    return state


def test_high_score_routes_to_finalize():
    state = make_state(score=90)

    assert route_after_critique(state) == "finalize"


def test_low_score_routes_to_revise():
    state = make_state(score=50)

    assert route_after_critique(state) == "revise"


def test_max_revisions_routes_to_finalize():
    state = make_state(score=50, revision_count=2)

    assert route_after_critique(state) == "finalize"


def test_critical_violation_blocks_approval():
    state = make_state(
        score=95,
        feedback=["[CRITICAL_POLICY_VIOLATION]"],
    )

    assert route_after_critique(state) == "revise"


def test_critical_violation_after_max_revisions_routes_to_finalize():
    state = make_state(
        score=95,
        feedback=["[CRITICAL_POLICY_VIOLATION]"],
        revision_count=2,
    )

    assert route_after_critique(state) == "finalize"


def test_workflow_compiles():
    app = build_workflow()

    assert app is not None
    assert callable(app.invoke)



def test_workflow_has_expected_nodes():
    app = build_workflow()
    graph_nodes = set(app.get_graph().nodes.keys())

    assert "draft" in graph_nodes
    assert "critique" in graph_nodes
    assert "revise" in graph_nodes
    assert "finalize" in graph_nodes
    assert "human_review" in graph_nodes




def test_workflow_runs_until_approval(monkeypatch):
    from src.graph import workflow

    def fake_draft(state):
        return {
            "draft": "پاسخ آزمایشی",
            "model_error": None,
            "history": [
                {"step": "draft", "message": "Test draft"}
            ],
        }

    def fake_critique(state):
        return {
            "score": 95,
            "feedback": [],
            "history": [
                {"step": "critique", "message": "Score: 95"}
            ],
        }

    def fake_revise(state):
        raise AssertionError("Revision should not run.")

    def fake_finalize(state):
        return {
            "approved": True,
            "status": "approved",
            "history": [
                {"step": "finalize", "message": "Approved"}
            ],
        }

    monkeypatch.setattr(workflow, "draft_node", fake_draft)
    monkeypatch.setattr(workflow, "critique_node", fake_critique)
    monkeypatch.setattr(workflow, "revise_node", fake_revise)
    monkeypatch.setattr(workflow, "finalize_node", fake_finalize)

    app = workflow.build_workflow()

    state = create_initial_state(
        complaint="مبلغ از حسابم کم شده اما سفارش ثبت نشده است.",
        customer_id="CUST-001",
    )

    result = app.invoke(
        state,
        config={
            "configurable": {"thread_id": "test-approval-001"},
            "recursion_limit": 20,
        },
    )

    assert result["status"] == "approved"
    assert result["approved"] is True
    assert result["score"] == 95







def test_approved_result_skips_human_review():
    from src.graph.workflow import route_after_finalize

    state = make_state()
    state["status"] = "approved"

    assert route_after_finalize(state) == "end"


def test_needs_human_review_routes_to_human_node():
    from src.graph.workflow import route_after_finalize

    state = make_state()
    state["status"] = "needs_human_review"

    assert route_after_finalize(state) == "human_review"
