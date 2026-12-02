
import uuid
from datetime import datetime

import streamlit as st

from src.ai.client import create_llm
from src.ai.critic import evaluate_draft
from src.core.config import get_settings
from src.graph.workflow import run_workflow, resume_workflow


# ---------------------------------------------------------
# Page configuration
# ---------------------------------------------------------

st.set_page_config(
    page_title="Persian Support Quality Workflow",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="expanded",
)


# ---------------------------------------------------------
# Persian RTL styling
# ---------------------------------------------------------

st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Vazirmatn:wght@400;500;600;700;800&display=swap');

    html, body, [class*="css"], [data-testid="stAppViewContainer"] {
        font-family: 'Vazirmatn', sans-serif;
    }

    .stApp {
        direction: rtl;
        text-align: right;
    }

    [data-testid="stSidebar"] {
        direction: rtl;
        text-align: right;
    }

    [data-testid="stMetric"] {
        direction: rtl;
        text-align: right;
        background: rgba(128, 128, 128, 0.08);
        padding: 14px;
        border-radius: 12px;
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
        margin-bottom: 8px;
    }

    .hero p {
        color: #dbeafe;
        margin-bottom: 0;
    }

    .notice {
        padding: 14px;
        border-radius: 10px;
        background: rgba(245, 158, 11, 0.10);
        border: 1px solid rgba(245, 158, 11, 0.35);
        margin: 12px 0;
    }

    .ltr {
        direction: ltr;
        text-align: left;
        font-family: monospace;
    }

    div.stButton > button {
        border-radius: 9px;
        min-height: 42px;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


# ---------------------------------------------------------
# Session state
# ---------------------------------------------------------

if "thread_id" not in st.session_state:
    st.session_state.thread_id = None

if "workflow_result" not in st.session_state:
    st.session_state.workflow_result = None

if "last_run_time" not in st.session_state:
    st.session_state.last_run_time = None


def start_new_session():
    st.session_state.thread_id = None
    st.session_state.workflow_result = None
    st.session_state.last_run_time = None


def has_human_interrupt(result):
    return bool(result and result.get("__interrupt__"))


def get_interrupt_payload(result):
    interrupts = result.get("__interrupt__", [])

    if not interrupts:
        return {}

    return getattr(interrupts[0], "value", {}) or {}


# ---------------------------------------------------------
# Labels and presentation helpers
# ---------------------------------------------------------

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


def show_workflow_history(history):
    if not history:
        st.info("هنوز سابقه‌ای برای این اجرا ثبت نشده است.")
        return

    for index, event in enumerate(history, start=1):
        step = event.get("step", "unknown")
        message = event.get("message", "")

        labels = {
            "draft": "تولید پاسخ اولیه",
            "critique": "ارزیابی کیفیت",
            "revise": "اصلاح پاسخ",
            "finalize": "تصمیم نهایی",
            "human_review": "بررسی انسانی",
        }

        with st.container(border=True):
            col1, col2 = st.columns([1, 5])

            with col1:
                st.markdown(f"**مرحله {index}**")

            with col2:
                st.markdown(f"**{labels.get(step, step)}**")
                st.caption(message)


def show_quality_criteria(draft):
    critique = evaluate_draft(draft)

    st.subheader("ارزیابی معیارهای کیفیت")
    st.metric("امتیاز ارزیابی مجدد پاسخ فعلی", f"{critique.score}/100")

    for key, criterion in critique.criteria.items():
        label = CRITERIA_LABELS.get(key, key)

        col1, col2 = st.columns([5, 1])

        with col1:
            st.markdown(f"**{label}**")
            st.progress(
                criterion.score / criterion.max_score
                if criterion.max_score
                else 0
            )
            st.caption(criterion.feedback)

        with col2:
            st.markdown(
                f"**{criterion.score}/{criterion.max_score}**"
            )

        st.divider()


# ---------------------------------------------------------
# Sidebar
# ---------------------------------------------------------

with st.sidebar:
    st.title("کنترل پنل")

    st.markdown("### تنظیمات مدل")

    try:
        settings = get_settings()

        st.success("تنظیمات پروژه بارگذاری شد.")
        st.caption(f"Provider: OpenRouter")
        st.caption(f"Model: {settings.openrouter_model or 'Not configured'}")
        st.caption(
            f"Quality threshold: {settings.quality_threshold}/100"
        )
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

            except Exception:
                st.error(
                    "اتصال برقرار نشد. تنظیمات API و وضعیت سرویس را بررسی کن."
                )

    except Exception:
        st.error("بارگذاری تنظیمات پروژه با خطا مواجه شد.")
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


# ---------------------------------------------------------
# Header
# ---------------------------------------------------------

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
        این نسخه یک پروتوتایپ عمومی است. لطفاً فقط شکایت‌های آزمایشی وارد کن.
        اطلاعات واقعی مشتری، رمز عبور، کد یک‌بارمصرف و اطلاعات بانکی را وارد نکن.
    </div>
    """,
    unsafe_allow_html=True,
)


# ---------------------------------------------------------
# New complaint form
# ---------------------------------------------------------

st.header("ثبت شکایت جدید")

with st.form("complaint_form", clear_on_submit=False):
    customer_id = st.text_input(
        "شناسه آزمایشی مشتری",
        value="CUST-DEMO-001",
        max_chars=80,
    )

    complaint = st.text_area(
        "متن شکایت مشتری",
        placeholder=(
            "مثال: سه روز است مبلغ از حسابم کم شده اما سفارش ثبت نشده است."
        ),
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

                st.success("گردش کار با موفقیت اجرا شد.")
                st.rerun()

            except Exception:
                st.error(
                    "اجرای workflow ناموفق بود. تنظیمات، دیتابیس و لاگ برنامه را بررسی کن."
                )


# ---------------------------------------------------------
# Workflow result
# ---------------------------------------------------------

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
        st.metric(
            "وضعیت تأیید",
            "بله" if approved else "خیر",
        )

    with col4:
        st.metric("وضعیت گردش کار", status_label)

    st.caption(
        f"Thread ID: {st.session_state.thread_id}"
    )

    if st.session_state.last_run_time:
        st.caption(
            f"زمان اجرای این نشست: {st.session_state.last_run_time}"
        )

    # Model fallback information
    model_error = result.get("model_error")
    history = result.get("history", [])

    fallback_used = bool(model_error) or any(
        "fallback" in str(event.get("message", "")).lower()
        for event in history
    )

    if fallback_used:
        st.warning(
            "در یکی از مراحل تولید یا اصلاح پاسخ، از Offline Fallback استفاده شده است."
        )
    else:
        st.success(
            "در مراحل ثبت‌شده، نشانه‌ای از استفاده از Offline Fallback وجود ندارد."
        )

    # Final response
   
    # Final response

    draft = result.get("draft", "")
    final_response = result.get("final_response", "")
    response_source = result.get("response_source", "none")

    st.subheader("پاسخ پیشنهادی هوش مصنوعی")

    st.text_area(
        "پاسخ اولیه یا اصلاح‌شده AI",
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
            source_label = "Human-written response"
        else:
            st.success("این پاسخ توسط AI تولید و تأیید شده است.")
            source_label = "AI-generated response"

        st.text_area(
            "متن پاسخ نهایی",
            value=final_response,
            height=220,
            disabled=True,
            key=f"final_response_{st.session_state.thread_id}",
        )

        st.caption(f"Response source: {source_label}")

        st.download_button(
            "دریافت پاسخ نهایی به صورت فایل متنی",
            data=final_response,
            file_name="final_support_response.txt",
            mime="text/plain",
            use_container_width=True,
        )

    elif status == "needs_human_review":
        st.info(
            "هنوز پاسخ نهایی ثبت نشده است. "
            "برای تکمیل پرونده، تصمیم کارشناس انسانی لازم است."
        )

    elif status == "rejected":
        st.error("برای این پرونده پاسخ نهایی تأییدشده‌ای ثبت نشده است.")



    # Critic details
    with st.expander("مشاهده جزئیات ارزیابی کیفیت", expanded=True):
        show_quality_criteria(draft)

    # Feedback
    with st.expander("مشاهده بازخورد ارزیاب"):
        feedback = result.get("feedback", [])

        if feedback:
            for item in feedback:
                if item == "[CRITICAL_POLICY_VIOLATION]":
                    st.error("نقض معیار مربوط به وعده‌های غیرمجاز تشخیص داده شد.")
                else:
                    st.warning(item)
        else:
            st.success("بازخورد منفی ثبت نشده است.")

    # Workflow history
    with st.expander("مشاهده تاریخچه مراحل اجرا", expanded=True):
        show_workflow_history(history)

    # Human review
   



    # Human review

    if has_human_interrupt(result):
        st.divider()
        st.header("بررسی و پاسخ‌گویی انسانی")

        interrupt_payload = get_interrupt_payload(result)

        st.warning(
            "پاسخ AI به حد نصاب کیفیت نرسیده است. "
            "برای تکمیل پرونده، تصمیم کارشناس انسانی لازم است."
        )

        st.markdown("### اطلاعات درخواست")

        st.write(
            interrupt_payload.get(
                "instructions",
                "پاسخ را بررسی و درباره آن تصمیم‌گیری کن.",
            )
        )

        st.markdown("**شکایت مشتری**")
        st.info(interrupt_payload.get("complaint", ""))

        st.markdown("**پاسخ پیشنهادی AI**")
        st.text_area(
            "پاسخ پیشنهادی برای بررسی",
            value=interrupt_payload.get("draft", ""),
            height=160,
            disabled=True,
            key=f"review_draft_{st.session_state.thread_id}",
        )

        st.metric(
            "امتیاز کیفیت پاسخ AI",
            f"{interrupt_payload.get('quality_score', 0)}/100",
        )

        critic_feedback = interrupt_payload.get("critic_feedback", [])

        if critic_feedback:
            with st.expander("دلایل نیاز به بررسی انسانی", expanded=True):
                for item in critic_feedback:
                    if item == "[CRITICAL_POLICY_VIOLATION]":
                        st.error("نقض معیار وعده‌های غیرمجاز")
                    else:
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
                placeholder=(
                    "اگر گزینه نوشتن پاسخ انسانی را انتخاب کردی، "
                    "متن پاسخ قابل ارسال به مشتری را اینجا بنویس."
                ),
                height=180,
                max_chars=5000,
            )

            human_feedback = st.text_area(
                "یادداشت داخلی کارشناس (اختیاری)",
                placeholder=(
                    "دلیل تصمیم، نکته اصلاحی یا توضیح داخلی "
                    "برای ثبت در تاریخچه."
                ),
                height=100,
                max_chars=2000,
            )

            review_submitted = st.form_submit_button(
                "ثبت تصمیم کارشناس",
                type="primary",
                use_container_width=True,
            )

            if review_submitted:
                if decision == "respond" and not human_response.strip():
                    st.error(
                        "برای ثبت پاسخ انسانی، نوشتن متن پاسخ الزامی است."
                    )

                else:
                    try:
                        with st.spinner(
                            "در حال ثبت تصمیم و پاسخ کارشناس..."
                        ):
                            resumed_result = resume_workflow(
                                thread_id=st.session_state.thread_id,
                                decision=decision,
                                feedback=human_feedback.strip() or None,
                                response_text=human_response.strip(),
                            )

                        st.session_state.workflow_result = resumed_result
                        st.success("تصمیم کارشناس با موفقیت ثبت شد.")
                        st.rerun()

                    except Exception:
                        st.error(
                            "ثبت تصمیم ناموفق بود. "
                            "وضعیت checkpoint و گزارش خطای برنامه را بررسی کن."
                        )

    elif status == "approved":
        if result.get("response_source") == "human":
            st.success(
                "پاسخ نهایی توسط کارشناس انسانی ثبت شده است."
            )
        elif result.get("response_source") == "ai":
            st.success(
                "پاسخ توسط سیستم تأیید خودکار شده است."
            )
        else:
            st.success("پاسخ تأیید شده است.")

    elif status == "rejected":
        st.error(
            "پاسخ توسط کارشناس رد شده است. "
            "این پرونده پاسخ نهایی تأییدشده ندارد."
        )

    elif status == "needs_human_review":
        st.warning("این اجرا نیازمند بررسی انسانی است.")


# ---------------------------------------------------------
# Footer
# ---------------------------------------------------------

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
