
from typing import Annotated, Literal, TypedDict
from operator import add


WorkflowStatus = Literal[
    "pending",
    "approved",
    "needs_human_review",
    "rejected",
]

HumanDecision = Literal["approve", "respond", "reject"]

ResponseSource = Literal["ai", "human", "none"]

HistoryEvent = dict[str, object]


class SupportWorkflowState(TypedDict):
    """Shared state passed between LangGraph nodes."""

    complaint: str
    customer_id: str

    draft: str
    final_response: str
    response_source: ResponseSource

    score: int
    feedback: list[str]

    revision_count: int

    status: WorkflowStatus
    approved: bool

    human_decision: HumanDecision | None
    human_feedback: str | None

    model_error: str | None

    history: Annotated[list[HistoryEvent], add]

    sources: list[str]


def create_initial_state(
    complaint: str,
    customer_id: str = "anonymous",
) -> SupportWorkflowState:
    """Create a clean initial state for a support workflow."""

    complaint = complaint.strip()
    customer_id = customer_id.strip()

    if not complaint:
        raise ValueError("Complaint cannot be empty.")

    if not customer_id:
        raise ValueError("Customer ID cannot be empty.")

    return {
        "complaint": complaint,
        "customer_id": customer_id,
        "draft": "",
        "final_response": "",
        "response_source": "none",
        "score": 0,
        "feedback": [],
        "revision_count": 0,
        "status": "pending",
        "approved": False,
        "human_decision": None,
        "human_feedback": None,
        "model_error": None,
        "history": [],
        "sources": [],
    }
