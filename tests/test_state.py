
import pytest

from src.graph.state import create_initial_state


def test_create_initial_state():
    state = create_initial_state(
        complaint="سه روز است مبلغ از حسابم کم شده اما سفارش ثبت نشده",
        customer_id="CUSTOMER-100",
    )

    assert state["complaint"] == (
        "سه روز است مبلغ از حسابم کم شده اما سفارش ثبت نشده"
    )

    assert state["customer_id"] == "CUSTOMER-100"
    assert state["draft"] == ""
    assert state["score"] == 0
    assert state["feedback"] == []
    assert state["revision_count"] == 0
    assert state["status"] == "pending"
    assert state["approved"] is False
    assert state["model_error"] is None
    assert state["history"] == []
    assert state["sources"] == []


def test_complaint_is_stripped():
    state = create_initial_state(
        complaint="  مشکل در پرداخت  "
    )

    assert state["complaint"] == "مشکل در پرداخت"


def test_empty_complaint_raises_error():
    with pytest.raises(ValueError):
        create_initial_state("   ")


def test_empty_customer_id_raises_error():
    with pytest.raises(ValueError):
        create_initial_state(
            complaint="مشکل در سفارش",
            customer_id="   ",
        )
