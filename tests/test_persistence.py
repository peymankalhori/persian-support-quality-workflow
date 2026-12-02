# tests/test_persistence.py

from types import SimpleNamespace

from src.graph import workflow
from src.graph.persistence import open_checkpointer
from src.graph.state import create_initial_state


def test_sqlite_checkpointer_persists_workflow_state(
    tmp_path,
    monkeypatch,
):
    database_path = tmp_path / "test_workflow.db"

    settings = SimpleNamespace(
        database_path=str(database_path),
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
            "draft": f"Response for {state['customer_id']}",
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
    monkeypatch.setattr(workflow, "finalize_node", fake_finalize)

    result = workflow.run_workflow(
        complaint="سفارش من ثبت نشده است.",
        customer_id="CUST-101",
        thread_id="THREAD-101",
    )

    assert result["status"] == "approved"
    assert database_path.exists()

    # Reopen the database and verify that the checkpoint is still there.
    with open_checkpointer(str(database_path)) as checkpointer:
        app = workflow.build_workflow(checkpointer=checkpointer)

        snapshot = app.get_state(
            {
                "configurable": {
                    "thread_id": "THREAD-101",
                }
            }
        )

    assert snapshot.values["customer_id"] == "CUST-101"
    assert snapshot.values["status"] == "approved"
    assert snapshot.values["draft"] == "Response for CUST-101"


def test_different_threads_keep_separate_states(
    tmp_path,
    monkeypatch,
):
    database_path = tmp_path / "isolated_workflows.db"

    settings = SimpleNamespace(
        database_path=str(database_path),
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
            "draft": f"Response for {state['customer_id']}",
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
    monkeypatch.setattr(workflow, "finalize_node", fake_finalize)

    workflow.run_workflow(
        complaint="درخواست اول",
        customer_id="CUST-201",
        thread_id="THREAD-201",
    )

    workflow.run_workflow(
        complaint="درخواست دوم",
        customer_id="CUST-202",
        thread_id="THREAD-202",
    )

    with open_checkpointer(str(database_path)) as checkpointer:
        app = workflow.build_workflow(checkpointer=checkpointer)

        first_snapshot = app.get_state(
            {"configurable": {"thread_id": "THREAD-201"}}
        )

        second_snapshot = app.get_state(
            {"configurable": {"thread_id": "THREAD-202"}}
        )

    assert first_snapshot.values["customer_id"] == "CUST-201"
    assert second_snapshot.values["customer_id"] == "CUST-202"

    assert first_snapshot.values["draft"] == "Response for CUST-201"
    assert second_snapshot.values["draft"] == "Response for CUST-202"