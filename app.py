
import uuid
from datetime import datetime

import streamlit as st

from src.ai.client import create_llm
from src.ai.critic import evaluate_draft
from src.core.config import get_settings
from src.graph.workflow import run_workflow, resume_workflow


st.set_page_config(
    page_title="Persian Support Quality Workflow",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="expanded",
)


st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Vazirmatn:wght@400;500;600;700;800&display=swap');

    html, body, [class*="css"], [data-testid="stAppViewContainer"] {
        font-family: 'Vazirmatn', sans-serif;
    }

    .stApp, [data-testid="stSidebar"] {
        direction: rtl;
        text-align: right;
    }

    .hero {
        padding: 24px;
        border-radius: 16px;
        background: linear-gradient(120deg, #172554, #1e3a8a);
        color: white;
        margin-bottom: 20px;
    }

    .hero h1 {
        color: white;
        font-size: 28px;
    }

    .hero p {
        color: #dbeafe;
    }

    .notice {
        padding: 14px;
        border-radius: 10px;
        background: rgba(245, 158, 11, 0.10);
        border: 1px solid rgba(245, 158, 11, 0.35);
        margin: 12px 0;
    }

    div.stButton > button {
        border-radius: 9px;
        min-height: 42px;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


if "thread_id" not in st.session_state:
    st.session_state.thread_id = None

if "workflow_result" not in st.session_state:
    st.session_state.workflow_result = None

if "last_run_time" not in st.session_state:
    st.session_state.last_run_time = None


STATUS_LABELS = {
    "pending": "در حال پردازش",
    "approved": "تأیید شده",
    "needs_human_review": "نیازمند بررسی انسانی",
    "rejected": "رد شده",
}

CRITERIA_LABELS = {
    "respect_and_empathy": "احترام و همدلی",
    "clear_apology": "عذرخواهی شفاف",
    "next_action": "اقدام بعدی مشخص",
    "followup": "روش پیگیری",
    "authorized_promises": "پرهیز از وعده غیرمجاز",
    "appropriate_length": "طول مناسب پاسخ",
}


def start_new_session():
    st.session_state.thread_id = None
    st.session_state.workflow_result = None
    st.session_state.last_run_time = None


def has_human_interrupt(result):
    return bool(result and result.get("__interrupt__"))


def get_interrupt_payload(result):
    interrupts = result.get("__interrupt__", [])

    if interrupts:
        payload = getattr(interrupts[0], "value", None)

        if isinstance(payload, dict):
            return payload

    return {}


def show_workflow_history(history):
    if not history:
        st.info("هنوز سابقه‌ای برای این اجرا ثبت نشده است.")
        return

    labels = {
        "draft": "تولید پاسخ اولیه",
        "critique": "ارزیابی کیفیت",
        "revise": "اصلاح پاسخ",
        "finalize": "تصمیم نهایی",
        "human_review": "بررسی انسانی",
    }

    for index, event in enumerate(history, start=1):
        with st.container(border=True):
            st.markdown(f"**مرحله {index}**")
            step = event.get("step", "unknown")
            st.markdown(f"**{labels.get(step, step)}**")
            st.caption(event.get("message", ""))


def show_quality_criteria(draft):
    critique = evaluate_draft(draft)

    st.subheader("ارزیابی معیارهای کیفیت")
    st.metric("امتیاز ارزیابی مجدد پاسخ فعلی", f"{critique.score}/100")

    for key, criterion in critique.criteria.items():
        label = CRITERIA_LABELS.get(key, key)

        st.markdown(f"**{label}**")

        progress = (
            criterion.score / criterion.max_score
            if criterion.max_score
            else 0
        )

        st.progress(progress)
        st.caption(
            f"{criterion.score}/{criterion.max_score} — "
            f"{criterion.feedback}"
        )

        st.divider()


def render_human_review(result):
    """Render the human review form only for a real graph interrupt."""

    if not has_human_interrupt(result):
        return

    payload = get_interrupt_payload(result)

    st.divider()
    st.header("بررسی و پاسخ‌گویی انسانی")

    st.warning(
        "پاسخ AI به حدنصاب کیفیت نرسیده است. "
        "تصمیم کارشناس انسانی برای تکمیل پرونده لازم است."
    )

    st.markdown("### اطلاعات درخواست")

    st.write(
        payload.get(
            "instructions",
            "پاسخ را بررسی و درباره آن تصمیم‌گیری کن.",
        )
    )

    st.markdown("**شکایت مشتری**")
    st.info(payload.get("complaint", ""))

    st.markdown("**پاسخ پیشنهادی AI**")

    st.text_area(
        "پاسخ پیشنهادی برای بررسی",
        value=payload.get("draft", ""),
        height=160,
        disabled=True,
        key=f"review_draft_{st.session_state.thread_id}",
    )

    st.metric(
        "امتیاز کیفیت پاسخ AI",
        f"{payload.get('quality_score', 0)}/100",
    )

    critic_feedback = payload.get("critic_feedback", [])

    if critic_feedback:
        with st.expander("دلایل نیاز به بررسی انسانی", expanded=True):
            for item in critic_feedback:
                st.warning(item)

    with st.form("human_review_form"):
        st.subheader("تصمیم کارشناس")

        decision = st.radio(
            "اقدام موردنظر",
            options=["approve", "respond", "reject"],
            format_func=lambda value: {
                "approve": "تأیید پاسخ AI",
                "respond": "نوشتن و ثبت پاسخ توسط انسان",
                "reject": "رد پاسخ و ارجاع پرونده",
            }[value],
        )

        human_response = st.text_area(
            "متن پاسخ کارشناس",
            placeholder="متن پاسخ نهایی قابل ارسال به مشتری را بنویس.",
            height=180,
            max_chars=5000,
        )

        human_feedback = st.text_area(
            "یادداشت داخلی کارشناس (اختیاری)",
            height=100,
            max_chars=2000,
        )

        submitted = st.form_submit_button(
            "ثبت تصمیم کارشناس",
            type="primary",
            use_container_width=True,
        )

        if submitted:
            if decision == "respond" and not human_response.strip():
                st.error("برای ثبت پاسخ انسانی، نوشتن متن پاسخ الزامی است.")

            else:
                try:
                    with st.spinner("در حال ثبت تصمیم کارشناس..."):
                        resumed_result = resume_workflow(
                            thread_id=st.session_state.thread_id,
                            decision=decision,
                            feedback=human_feedback.strip() or None,
                            response_text=human_response.strip(),
                        )

                    st.session_state.workflow_result = resumed_result
                    st.success("تصمیم کارشناس ثبت شد.")
                    st.rerun()

                except Exception as exc:
                    st.error(f"ثبت تصمیم ناموفق بود: {exc}")


with st.sidebar:
    st.title("کنترل پنل")
    st.markdown("### تنظیمات مدل")

    try:
        settings = get_settings()

        st.success("تنظیمات پروژه بارگذاری شد.")
        st.caption("Provider: OpenRouter")
        st.caption(f"Model: {settings.openrouter_model}")
        st.caption(f"Quality threshold: {settings.quality_threshold}/100")
        st.caption(f"Maximum revisions: {settings.max_revisions}")

        if settings.openrouter_api_key:
            st.success("API Key تنظیم شده است.")
        else:
            st.warning("API Key تنظیم نشده است.")

        if st.button("تست اتصال OpenRouter", use_container_width=True):
            try:
                llm = create_llm(settings)
                response = llm.invoke(
                    "فقط عبارت «اتصال موفق بود» را به فارسی بنویس."
                )
                st.success("اتصال به مدل موفق بود.")
                st.write(response.content)

            except Exception as exc:
                st.error(f"اتصال برقرار نشد: {exc}")

    except Exception as exc:
        st.error(f"بارگذاری تنظیمات ناموفق بود: {exc}")
        settings = None

    st.divider()
    st.markdown("### نشست فعلی")

    if st.session_state.thread_id:
        st.code(st.session_state.thread_id)
    else:
        st.caption("هنوز اجرایی ایجاد نشده است.")

    if st.button("شروع درخواست جدید", use_container_width=True):
        start_new_session()
        st.rerun()

    st.divider()
    st.caption("Persian Support Quality Workflow")
    st.caption("AI Prototype | LangGraph | Streamlit | SQLite")


st.markdown(
    """
    <div class="hero">
        <h1>دستیار هوشمند کنترل کیفیت پاسخ‌های پشتیبانی</h1>
        <p>
            تولید پاسخ، ارزیابی خودکار، اصلاح چندمرحله‌ای و بررسی انسانی
            با استفاده از LangGraph و مدل‌های زبانی
        </p>
    </div>
    """,
    unsafe_allow_html=True,
)

st.markdown(
    """
    <div class="notice">
        <strong>نکته حریم خصوصی:</strong>
        این نسخه یک پروتوتایپ عمومی است. فقط شکایت‌های آزمایشی وارد کن.
        اطلاعات واقعی مشتری، رمز عبور، کد یک‌بارمصرف و اطلاعات بانکی را وارد نکن.
    </div>
    """,
    unsafe_allow_html=True,
)


st.header("ثبت شکایت جدید")

with st.form("complaint_form", clear_on_submit=False):
    customer_id = st.text_input(
        "شناسه آزمایشی مشتری",
        value="CUST-DEMO-001",
        max_chars=80,
    )

    complaint = st.text_area(
        "متن شکایت مشتری",
        placeholder="مثال: سه روز است مبلغ از حسابم کم شده اما سفارش ثبت نشده است.",
        height=160,
        max_chars=3000,
    )

    submitted = st.form_submit_button(
        "اجرای گردش کار هوشمند",
        type="primary",
        use_container_width=True,
    )

    if submitted:
        if not complaint.strip():
            st.error("لطفاً متن شکایت را وارد کن.")

        elif not customer_id.strip():
            st.error("شناسه مشتری نمی‌تواند خالی باشد.")

        else:
            new_thread_id = str(uuid.uuid4())

            try:
                with st.spinner(
                    "در حال اجرای مراحل تولید، ارزیابی و اصلاح پاسخ..."
                ):
                    result = run_workflow(
                        complaint=complaint.strip(),
                        customer_id=customer_id.strip(),
                        thread_id=new_thread_id,
                    )

                st.session_state.thread_id = new_thread_id
                st.session_state.workflow_result = result
                st.session_state.last_run_time = datetime.now().strftime(
                    "%Y-%m-%d %H:%M:%S"
                )

                st.success("گردش کار اجرا شد.")
                st.rerun()

            except Exception as exc:
                st.error(f"اجرای workflow ناموفق بود: {exc}")


result = st.session_state.workflow_result

if result:
    st.divider()
    st.header("نتیجه اجرای گردش کار")

    status = result.get("status", "pending")
    status_label = STATUS_LABELS.get(status, status)

    score = result.get("score", 0)
    revision_count = result.get("revision_count", 0)
    approved = result.get("approved", False)

    col1, col2, col3, col4 = st.columns(4)

    with col1:
        st.metric("امتیاز کیفیت", f"{score}/100")

    with col2:
        st.metric("تعداد اصلاحات", revision_count)

    with col3:
        st.metric("وضعیت تأیید", "بله" if approved else "خیر")

    with col4:
        st.metric("وضعیت گردش کار", status_label)

    st.caption(f"Thread ID: {st.session_state.thread_id}")

    if st.session_state.last_run_time:
        st.caption(f"زمان اجرا: {st.session_state.last_run_time}")

    history = result.get("history", [])
    model_error = result.get("model_error")

    fallback_used = bool(model_error) or any(
        "fallback" in str(event.get("message", "")).lower()
        for event in history
    )

    if fallback_used:
        st.warning(
            "در یکی از مراحل تولید یا اصلاح پاسخ، از Offline Fallback استفاده شده است."
        )
    else:
        st.success("در مراحل ثبت‌شده، نشانه‌ای از Offline Fallback وجود ندارد.")

    draft = result.get("draft", "")
    final_response = result.get("final_response", "")
    response_source = result.get("response_source", "none")

    st.subheader("پاسخ پیشنهادی هوش مصنوعی")

    st.text_area(
        "پاسخ AI",
        value=draft,
        height=200,
        disabled=True,
        key=f"ai_draft_{st.session_state.thread_id}",
    )

    if final_response:
        st.divider()
        st.subheader("پاسخ نهایی قابل ارسال")

        if response_source == "human":
            st.success("این پاسخ توسط کارشناس انسانی نوشته شده است.")
        else:
            st.success("این پاسخ توسط AI تولید و تأیید شده است.")

        st.text_area(
            "متن پاسخ نهایی",
            value=final_response,
            height=220,
            disabled=True,
            key=f"final_response_{st.session_state.thread_id}",
        )

        st.download_button(
            "دریافت پاسخ نهایی به صورت فایل متنی",
            data=final_response,
            file_name="final_support_response.txt",
            mime="text/plain",
            use_container_width=True,
        )

    elif status == "rejected":
        st.error("برای این پرونده پاسخ نهایی تأییدشده‌ای ثبت نشده است.")

    with st.expander("مشاهده جزئیات ارزیابی کیفیت", expanded=True):
        show_quality_criteria(draft)

    with st.expander("مشاهده بازخورد ارزیاب"):
        feedback = result.get("feedback", [])

        if feedback:
            for item in feedback:
                st.warning(item)
        else:
            st.success("بازخورد منفی ثبت نشده است.")

    with st.expander("مشاهده تاریخچه مراحل اجرا", expanded=True):
        show_workflow_history(history)

    if has_human_interrupt(result):
        render_human_review(result)

    elif status == "needs_human_review":
        st.error(
            "وضعیت پرونده نیازمند بررسی انسانی است، اما گراف در نقطه توقف انسانی "
            "قرار نگرفته است. برای جلوگیری از ثبت تصمیم نامعتبر، فرم تصمیم نمایش داده نمی‌شود."
        )

    elif status == "approved":
        if response_source == "human":
            st.success("پاسخ نهایی توسط کارشناس انسانی ثبت شده است.")
        else:
            st.success("پاسخ توسط سیستم تأیید خودکار شده است.")

    elif status == "rejected":
        st.error("پاسخ توسط کارشناس رد شده است.")


st.divider()

st.markdown(
    """
    <div style="text-align:center; color:gray; padding:10px;">
        Persian Support Quality Workflow |
        Built with Python, LangGraph, OpenRouter and Streamlit
    </div>
    """,
    unsafe_allow_html=True,
)
