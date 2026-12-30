"""Lab2Viva — Agentic AI study assistant application shell (UI Rebuild 3.0).

Presentation layer: Burgundy + Stone design system, shared components, and a
single native sidebar navigation system. Business logic remains unchanged —
every page delegates to the existing services.
"""

import html
import uuid
from datetime import date, datetime

import streamlit as st

from lab2viva.config import get_settings
from lab2viva.database import DB_PATH, init_db, get_connection
from lab2viva.services.document_service import (
    delete_document,
    get_chunks,
    get_document,
    index_all_documents_if_needed,
    list_documents,
    process_upload,
)
from lab2viva.services.planner_service import (
    NoChunksError,
    PlannerService,
    PlannerError,
)
from lab2viva.services.quiz_service import (
    NoContentError,
    QuizError,
    QuizGenerationRequest,
    QuizService,
    QuizSubmission,
)
from lab2viva.services.rag_service import RAGService
from lab2viva.services.progress_service import ProgressService
from lab2viva.agent.orchestrator import AgentOrchestrator, OrchestratorError
from lab2viva.services.llm_service import LLMService, LLMError, LLMNotConfiguredError
from lab2viva.ui.icons import MATERIAL, svg_icon
from lab2viva.ui.layout import (
    page_config,
    apply_theme,
    sidebar,
    init_session,
    section_divider,
)
from lab2viva.ui.components import (
    page_header,
    section_heading,
    metric_card,
    metric_grid,
    empty_state,
    status_badge,
    study_session_card,
    study_sessions_list,
    citation_card,
    document_card,
    document_card_content,
    chunk_card_html,
    study_plan_card,
    study_plan_panel_html,
    quiz_attempt_card,
    chat_message_card,
    chat_welcome_screen,
    agent_activity_card,
    study_plan_overview,
    study_session_card_v2,
    plan_form_card,
    plan_history_selector,
    quiz_generation_form,
    quiz_question_card,
    quiz_result_summary,
    quiz_question_review_card,
    topic_performance_card,
    weak_topic_card,
    progress_overview_card,
    quiz_performance_card,
    quiz_score_history_section,
    recent_activity_card,
)

PAGES = [
    "Dashboard",
    "Documents",
    "AI Chat",
    "Study Planner",
    "Practice Tests",
    "Progress",
]


# ----------------------------------------------------------------------
# Small presentation helpers
# ----------------------------------------------------------------------
def _greeting() -> str:
    """Time-of-day greeting used as the Dashboard eyebrow."""
    hour = datetime.now().hour
    if hour < 12:
        return "Good morning"
    if hour < 18:
        return "Good afternoon"
    return "Good evening"


def _format_when(value: object, fmt: str = "%d %b %Y, %H:%M") -> str:
    """Format an ISO date/datetime string for compact UI labels."""
    if not value:
        return ""
    text = str(value)
    try:
        return datetime.fromisoformat(text.replace("Z", "+00:00")).strftime(fmt)
    except ValueError:
        return text[:16]


def _pct(value: object) -> str:
    """Format a stored percentage without noisy trailing zeros (75.0 -> 75%)."""
    try:
        return f"{float(value):g}%"
    except (TypeError, ValueError):
        return "—"


def _day_label(value: object) -> str:
    """Format a YYYY-MM-DD study day as e.g. 'Thu, 31 Dec 2026'."""
    try:
        return datetime.strptime(str(value)[:10], "%Y-%m-%d").strftime(
            "%a, %d %b %Y"
        )
    except ValueError:
        return str(value)


def _flash(kind: str, message: str) -> None:
    """Queue a transient alert shown on the next run of the Documents page."""
    entries = list(st.session_state.get("_flash") or [])
    entries.append((kind, message))
    st.session_state["_flash"] = entries


def _load_library_documents() -> list[dict]:
    """Return library documents enriched with indexing details from SQLite."""
    enriched: list[dict] = []
    for doc in list_documents(db_path=DB_PATH):
        item = dict(doc)
        detail = get_document(doc["id"], db_path=DB_PATH) or {}
        item["indexing_status"] = detail.get("indexing_status") or "pending"
        item["indexed_chunks"] = detail.get("indexed_chunks") or 0
        item["indexed_at"] = detail.get("indexed_at")
        enriched.append(item)
    return enriched


# ----------------------------------------------------------------------
# Dashboard — UI Rebuild 3.0
# ----------------------------------------------------------------------
def dashboard() -> None:
    """Dashboard — academic preparation overview."""
    page_header(
        "Dashboard",
        "Your academic preparation, organized in one place.",
        eyebrow=_greeting(),
        meta=date.today().strftime("%A, %d %B %Y"),
        meta_icon="calendar-days",
    )

    progress = ProgressService(db_path=DB_PATH)
    summary = progress.get_progress_summary()

    doc_count = summary["document_count"]
    session_stats = summary["session_stats"]
    quiz_stats = summary["quiz_stats"]
    average = quiz_stats["average_score"]

    # Key metrics — five cards with icon, label, value, and short description
    metric_grid(
        [
            {
                "label": "Documents",
                "value": str(doc_count),
                "help": "Files in your knowledge library",
                "icon": "documents",
            },
            {
                "label": "Study Sessions",
                "value": str(session_stats["total_sessions"]),
                "help": "Scheduled across study plans",
                "icon": "calendar-days",
            },
            {
                "label": "Completed Sessions",
                "value": str(session_stats["completed_sessions"]),
                "help": "Marked as done",
                "icon": "check-circle",
            },
            {
                "label": "Quiz Attempts",
                "value": str(quiz_stats["attempt_count"]),
                "help": "Graded practice tests",
                "icon": "quiz",
            },
            {
                "label": "Average Score",
                "value": f"{float(average):g}%" if average is not None else "—",
                "help": "Mean quiz percentage",
                "icon": "target",
            },
        ],
        columns=5,
    )

    # Main grid: Current Study Plan + Upcoming Sessions.
    # The keyed container lets CSS stack both panels when the content area is
    # too narrow for two readable columns (tablet width with sidebar open).
    with st.container(key="lv_dash_cols"):
        col_plan, col_sessions = st.columns([2, 3], gap="medium")

    with col_plan:
        with st.container(key="lv_card_plan"):
            st.markdown(
                '<div class="lv-card-head"><div>'
                '<div class="lv-card-title">Current Study Plan</div>'
                '<p class="lv-card-sub">Your latest exam preparation schedule</p>'
                "</div></div>",
                unsafe_allow_html=True,
            )
            planner = PlannerService(db_path=DB_PATH)
            plans = planner.get_plans()
            plan = planner.get_plan(plans[0]["id"]) if plans else None
            if plan is not None:
                sessions = planner.get_sessions(plan["id"])
                stats = planner.get_completion_stats(plan["id"])
                st.markdown(
                    study_plan_panel_html(plan, sessions, stats),
                    unsafe_allow_html=True,
                )
            else:
                empty_state(
                    "No study plan yet.",
                    "Create a study plan to organize your preparation before "
                    "your exam.",
                    icon="calendar-days",
                    inline=True,
                )
                if st.button(
                    "Open study planner",
                    key="empty_cta_planner",
                    icon=MATERIAL["planner"],
                    type="primary",
                ):
                    st.session_state["_navigate"] = "Study Planner"
                    st.rerun()

    with col_sessions:
        with st.container(key="lv_card_sessions"):
            st.markdown(
                '<div class="lv-card-head"><div>'
                '<div class="lv-card-title">Upcoming Sessions</div>'
                '<p class="lv-card-sub">Next sessions from your study plans</p>'
                "</div></div>",
                unsafe_allow_html=True,
            )
            pending = summary["pending_sessions"]
            if pending:
                study_sessions_list(pending, limit=5)
                if len(pending) > 5:
                    st.markdown(
                        f'<div class="lv-session-foot">Showing 5 of '
                        f"{len(pending)} upcoming sessions</div>",
                        unsafe_allow_html=True,
                    )
            else:
                empty_state(
                    "No upcoming sessions.",
                    "All scheduled sessions are complete, or no study plan "
                    "exists yet.",
                    icon="calendar-days",
                    inline=True,
                )

    # Recent quiz activity — full-width card of compact rows
    conn = get_connection(DB_PATH)
    try:
        rows = conn.execute(
            """
            SELECT q.id AS quiz_id, q.title, q.topic, qa.id AS attempt_id,
                   qa.score, qa.total_questions, qa.attempted_at,
                   (SELECT COUNT(*) FROM quiz_answers qa2
                    WHERE qa2.attempt_id = qa.id AND qa2.is_correct = 1)
                       AS correct_answers
            FROM quiz_attempts qa
            JOIN quizzes q ON q.id = qa.quiz_id
            ORDER BY qa.attempted_at DESC
            LIMIT 5
            """
        ).fetchall()
        recent_attempts = [dict(row) for row in rows]
    finally:
        conn.close()

    with st.container(key="lv_card_quiz_activity"):
        st.markdown(
            '<div class="lv-card-head"><div>'
            '<div class="lv-card-title">Recent Quiz Activity</div>'
            '<p class="lv-card-sub">Your latest practice test attempts</p>'
            "</div></div>",
            unsafe_allow_html=True,
        )
        if recent_attempts:
            for att in recent_attempts:
                quiz_attempt_card(att)
        else:
            empty_state(
                "No quiz attempts yet.",
                "Generate and take a practice test to see your scores and "
                "review answers here.",
                icon="quiz",
                inline=True,
            )
            if st.button(
                "Open practice tests",
                key="empty_cta_quiz",
                icon=MATERIAL["practice"],
                type="secondary",
            ):
                st.session_state["_navigate"] = "Practice Tests"
                st.rerun()


# ----------------------------------------------------------------------
# Progress page — Visual Redesign 2.0
# ----------------------------------------------------------------------
def progress_page() -> None:
    """Progress page — academic performance analytics dashboard."""
    page_header(
        "Your Progress",
        "Track your study activity, evaluate your performance, and see how far you've come.",
    )

    progress = ProgressService(db_path=DB_PATH)
    summary = progress.get_progress_summary()

    # Overview metrics
    section_heading("Overview")
    progress_overview_card(summary)
    section_divider()

    # Study activity
    section_heading("Study Activity")
    completed = progress.get_completed_sessions()
    if completed:
        activities = []
        for s in completed[:10]:
            activities.append({
                "title": s["topic"],
                "timestamp": s.get("completed_at", ""),
            })
        recent_activity_card(activities)
    else:
        empty_state(
            "No completed study sessions yet.",
            "Complete some study sessions in the Study Planner to see your activity history.",
        )
    section_divider()

    # Quiz performance
    section_heading("Quiz Performance")
    quiz_performance_card(summary["quiz_stats"])
    section_divider()

    # Quiz score history chart
    section_heading("Quiz Score History")
    conn = get_connection(DB_PATH)
    try:
        rows = conn.execute(
            """
            SELECT attempted_at, score
            FROM quiz_attempts
            ORDER BY attempted_at ASC
            """
        ).fetchall()
        attempts = [dict(row) for row in rows]
    finally:
        conn.close()

    quiz_score_history_section(attempts)
    section_divider()

    # Topic-wise performance
    section_heading("Topic-wise Performance")
    performance = progress.get_topic_performance()
    if performance:
        for topic in performance:
            topic_performance_card(topic)
    else:
        empty_state(
            "No topic performance data yet.",
            "Take at least two quiz questions per topic to generate "
            "topic-wise performance insights.",
            icon="chart",
        )
    section_divider()

    # Weak topics
    section_heading("Weak Topics")
    weak_topics = summary["weak_topics"]
    if weak_topics:
        st.caption(
            "Topics with accuracy below 50% across at least two answered questions."
        )
        for topic in weak_topics:
            weak_topic_card(topic)
    else:
        empty_state(
            "No weak topics identified.",
            "Weak topics appear when you have at least two answered questions "
            "in a topic with accuracy below 50%.",
            icon="target",
        )


# ----------------------------------------------------------------------
# Documents page — UI Rebuild 3.0
# ----------------------------------------------------------------------
CHUNKS_PER_PAGE = 5


def _render_chunks_panel(doc: dict) -> None:
    """Render the inline, paginated chunk preview for one document."""
    doc_id = doc["id"]
    chunks = get_chunks(doc_id, db_path=DB_PATH)
    total_pages = max(1, (len(chunks) + CHUNKS_PER_PAGE - 1) // CHUNKS_PER_PAGE)
    page_key = f"chunk_page_{doc_id}"
    page = int(st.session_state.get(page_key, 0) or 0)
    page = max(0, min(page, total_pages - 1))
    st.session_state[page_key] = page

    start_index = page * CHUNKS_PER_PAGE
    page_chunks = chunks[start_index : start_index + CHUNKS_PER_PAGE]

    with st.container(key=f"lv_chunks_{doc_id}"):
        if not chunks:
            st.markdown(
                '<div class="lv-chunks-head">'
                '<span class="lv-chunks-title">Chunks</span>'
                '<span class="lv-chunks-meta">0 chunks</span>'
                "</div>"
                '<div class="lv-chunks-meta">No chunks have been created for '
                "this document yet.</div>",
                unsafe_allow_html=True,
            )
            return

        first = start_index + 1
        last = start_index + len(page_chunks)
        head = (
            '<div class="lv-chunks-head">'
            f'<span class="lv-chunks-title">Chunks · {len(chunks)} total</span>'
            f'<span class="lv-chunks-meta">Showing {first}–{last} of {len(chunks)}</span>'
            "</div>"
        )
        body = "".join(chunk_card_html(chunk) for chunk in page_chunks)
        st.markdown(head + body, unsafe_allow_html=True)

        with st.container(
            horizontal=True,
            key=f"lv_chunk_pager_{doc_id}",
            vertical_alignment="center",
            horizontal_alignment="center",
            gap="small",
        ):
            if st.button(
                "Previous",
                key=f"rowbtn_chunk_prev_{doc_id}",
                icon=":material/chevron_left:",
                type="secondary",
                disabled=page <= 0,
            ):
                st.session_state[page_key] = page - 1
                st.rerun()
            st.markdown(
                f'<span class="lv-page-info">Page {page + 1} of {total_pages}</span>',
                unsafe_allow_html=True,
            )
            if st.button(
                "Next",
                key=f"rowbtn_chunk_next_{doc_id}",
                icon=":material/chevron_right:",
                icon_position="right",
                type="secondary",
                disabled=page >= total_pages - 1,
            ):
                st.session_state[page_key] = page + 1
                st.rerun()


def documents_page() -> None:
    """Documents upload, listing, indexing, and deletion page."""
    page_header(
        "Documents",
        "Manage your academic materials and knowledge library.",
    )

    # Transient feedback from the previous action (upload, index, delete)
    flashes = list(st.session_state.get("_flash") or [])
    st.session_state["_flash"] = []
    for kind, message in flashes:
        if kind == "error":
            st.error(message)
        else:
            st.success(message)

    docs = _load_library_documents()

    # --- Upload workspace -------------------------------------------------
    with st.container(key="lv_card_upload"):
        st.markdown(
            '<div id="lv-upload-workspace" class="lv-upload-head">'
            f'<span class="lv-upload-icon">{svg_icon("cloud-upload", 22)}</span>'
            '<div class="lv-upload-copy">'
            '<div class="lv-upload-title">Upload study material</div>'
            '<p class="lv-upload-sub">Add lecture notes, textbook chapters, or '
            "past papers. Lab2Viva extracts the text and splits it into chunks "
            "that can be indexed for AI search, study plans, and practice "
            "tests.</p>"
            '<div class="lv-upload-tags">'
            '<span class="lv-tag">PDF</span>'
            '<span class="lv-tag">DOCX</span>'
            '<span class="lv-tag">TXT</span>'
            '<span class="lv-tag lv-tag--muted">Up to 15 MB per file</span>'
            "</div>"
            "</div>"
            "</div>",
            unsafe_allow_html=True,
        )

        nonce = int(st.session_state.get("_upload_nonce", 0) or 0)
        uploaded = st.file_uploader(
            "Upload documents",
            type=["pdf", "docx", "txt"],
            accept_multiple_files=True,
            key=f"doc_uploader_{nonce}",
            label_visibility="collapsed",
        )

        if uploaded:
            with st.spinner("Processing uploaded files…"):
                for file in uploaded:
                    try:
                        data = file.read()
                        result = process_upload(data, file.name, db_path=DB_PATH)
                        _flash(
                            "success",
                            f"Processed '{result.original_name}' — "
                            f"{result.char_count:,} characters, "
                            f"{len(result.chunks)} chunks.",
                        )
                    except Exception as exc:
                        _flash(
                            "error",
                            f"Failed to process '{file.name}': {exc}",
                        )
            # Rotate the uploader key so the processed files are cleared and
            # cannot be re-processed on the next rerun.
            st.session_state["_upload_nonce"] = nonce + 1
            st.rerun()

    section_divider()
    section_heading("Document Library")

    indexed_count = sum(
        1 for doc in docs if doc.get("indexing_status") == "indexed"
    )
    chunk_total = sum(int(doc.get("chunk_count") or 0) for doc in docs)
    doc_word = "document" if len(docs) == 1 else "documents"
    chunk_word = "chunk" if chunk_total == 1 else "chunks"

    with st.container(
        horizontal=True,
        key="lv_toolbar_docs",
        vertical_alignment="center",
        gap="small",
        wrap=True,
    ):
        st.markdown(
            f'<div class="lv-toolbar-title">{len(docs)} {doc_word}</div>'
            f'<div class="lv-toolbar-sub">{indexed_count} indexed · '
            f"{chunk_total} {chunk_word} total</div>",
            unsafe_allow_html=True,
        )
        if st.button(
            "Index / sync",
            key="docs_index_sync",
            icon=MATERIAL["sync"],
            type="primary",
            disabled=not docs,
            help="Index new or updated documents into the search index",
        ):
            with st.spinner("Indexing documents…"):
                try:
                    results = index_all_documents_if_needed(db_path=DB_PATH)
                    total = sum(
                        v for v in results.values() if isinstance(v, int) and v > 0
                    )
                    if total > 0:
                        _flash(
                            "success",
                            f"Indexing complete. {total} chunks indexed.",
                        )
                    else:
                        _flash(
                            "success",
                            "Everything is already up to date — no chunks "
                            "needed indexing.",
                        )
                except Exception as exc:
                    _flash("error", f"Indexing failed: {exc}")
            st.rerun()
        if st.button(
            "Re-index all",
            key="docs_reindex_all",
            icon=MATERIAL["refresh"],
            type="secondary",
            disabled=not docs,
            help="Rebuild the search index for every document",
        ):
            with st.spinner("Re-indexing all documents…"):
                try:
                    rag = RAGService(db_path=DB_PATH)
                    total = 0
                    for doc in docs:
                        total += rag.index_document(doc["id"])
                    _flash(
                        "success",
                        f"Re-indexing complete. {total} chunks indexed across "
                        f"{len(docs)} {doc_word}.",
                    )
                except Exception as exc:
                    _flash("error", f"Re-indexing failed: {exc}")
            st.rerun()

    if not docs:
        with st.container(key="lv_card_docs_empty"):
            empty_state(
                "No documents in your library yet.",
                "Upload your first PDF, DOCX, or TXT file above to extract its "
                "text, create chunks, and make it searchable for AI chat, "
                "study plans, and practice tests.",
                icon="documents",
                action_html=(
                    '<a href="#lv-upload-workspace" class="lv-btn lv-btn--primary">'
                    f'{svg_icon("upload", 16)}<span>Upload a document</span></a>'
                ),
            )
        return

    for doc in docs:
        doc_id = doc["id"]
        doc_name = doc.get("original_name") or "this document"
        expanded = bool(st.session_state.get(f"expanded_{doc_id}", False))
        confirming = bool(st.session_state.get(f"confirm_delete_{doc_id}", False))

        with st.container(key=f"lv_card_doc_{doc_id}"):
            document_card_content(doc)

            with st.container(
                horizontal=True,
                key=f"lv_doc_actions_{doc_id}",
                vertical_alignment="center",
                gap="small",
                wrap=True,
            ):
                if st.button(
                    "Hide chunks" if expanded else "View chunks",
                    key=f"rowbtn_view_{doc_id}",
                    icon=":material/layers:",
                    type="secondary",
                ):
                    st.session_state[f"expanded_{doc_id}"] = not expanded
                    if not expanded:
                        st.session_state[f"chunk_page_{doc_id}"] = 0
                    st.rerun()
                if st.button(
                    "Delete",
                    key=f"rowbtn_delete_{doc_id}",
                    icon=MATERIAL["delete"],
                    type="secondary",
                ):
                    st.session_state[f"confirm_delete_{doc_id}"] = not confirming
                    st.rerun()

            if confirming:
                st.markdown(
                    '<div class="lv-confirm">'
                    f'<span class="lv-confirm-icon">{svg_icon("warning", 15)}</span>'
                    '<div class="lv-confirm-body">'
                    f'<div class="lv-confirm-title">Delete “'
                    f'{html.escape(doc_name, quote=True)}”?</div>'
                    '<div class="lv-confirm-text">This permanently removes the '
                    "document, its chunks, and its search index. This cannot "
                    "be undone.</div>"
                    "</div>"
                    "</div>",
                    unsafe_allow_html=True,
                )
                with st.container(
                    horizontal=True,
                    key=f"docs_delete_actions_{doc_id}",
                    vertical_alignment="center",
                    gap="small",
                    wrap=True,
                ):
                    if st.button(
                        "Cancel",
                        key=f"rowbtn_cancel_{doc_id}",
                        type="secondary",
                    ):
                        st.session_state.pop(f"confirm_delete_{doc_id}", None)
                        st.rerun()
                    if st.button(
                        "Delete permanently",
                        key=f"dangerbtn_confirm_{doc_id}",
                        icon=MATERIAL["delete"],
                        type="primary",
                    ):
                        # Remove vectors first: delete_document_index reads the
                        # chunk IDs from SQLite before the rows are deleted.
                        try:
                            RAGService(db_path=DB_PATH).delete_document_index(doc_id)
                        except Exception:
                            pass
                        try:
                            delete_document(doc_id, db_path=DB_PATH)
                            _flash(
                                "success",
                                f"Deleted '{doc_name}' and its chunks.",
                            )
                            st.session_state.pop(f"expanded_{doc_id}", None)
                            st.session_state.pop(f"chunk_page_{doc_id}", None)
                        except Exception as exc:
                            _flash(
                                "error",
                                f"Failed to delete '{doc_name}': {exc}",
                            )
                        st.session_state.pop(f"confirm_delete_{doc_id}", None)
                        st.rerun()

            if expanded:
                _render_chunks_panel(doc)


# ----------------------------------------------------------------------
# Study Planner page — Visual Redesign 2.0
# ----------------------------------------------------------------------
def planner_page() -> None:
    """Study Planner page — AI-generated study schedules from uploaded documents."""
    page_header(
        "Study Planner",
        "Organize your preparation into a structured study schedule.",
    )

    # Check for documents
    docs = list_documents(db_path=DB_PATH)
    if not docs:
        empty_state(
            "No documents uploaded yet.",
            "Upload academic documents in the Documents section before generating a study plan.",
        )
        if st.button(
            "Go to documents",
            key="empty_cta_goto_docs_planner",
            icon=MATERIAL["documents"],
            type="primary",
        ):
            st.session_state["_navigate"] = "Documents"
            st.rerun()
        return

    planner = PlannerService(db_path=DB_PATH)
    if not planner.llm.is_configured:
        st.warning(
            "OpenRouter API key is not configured. "
            "Set OPENROUTER_API_KEY in .env to generate AI-powered study plans."
        )

    # Plan creation form
    form_result = plan_form_card()
    if form_result:
        exam_date = form_result["exam_date"]
        daily_hours = form_result["daily_hours"]
        planner_instance = form_result["planner"]

        if exam_date is None:
            st.error("Please select an exam date.")
        elif exam_date <= date.today():
            st.error("Exam date must be in the future.")
        else:
            try:
                chunks = planner_instance._get_all_chunks()
                if not chunks:
                    st.error(
                        "No extracted content found. "
                        "Upload and process documents first."
                    )
                else:
                    with st.spinner("Extracting topics from your documents..."):
                        topics = planner_instance.extract_topics(chunks)
                    st.info(f"Identified {len(topics)} topics from your material.")

                    with st.spinner("Building your study schedule..."):
                        schedule = planner_instance.generate_schedule(
                            exam_date, daily_hours, topics
                        )

                    plan_id = planner_instance.save_plan(
                        exam_date, daily_hours, schedule["sessions"]
                    )
                    st.session_state["current_plan_id"] = plan_id
                    st.success(
                        f"Study plan created! {schedule['session_count']} sessions "
                        f"scheduled across {schedule['available_days']} days."
                    )
                    st.rerun()
            except NoChunksError as exc:
                st.error(str(exc))
            except LLMNotConfiguredError as exc:
                st.error(str(exc))
            except PlannerError as exc:
                st.error(str(exc))
            except Exception as exc:
                st.error(f"Unexpected error: {exc}")

    section_divider()

    # Display current or latest plan
    plan_id = st.session_state.get("current_plan_id")
    if plan_id is None:
        plans = planner.get_plans()
        if plans:
            plan_id = plans[0]["id"]
            st.session_state["current_plan_id"] = plan_id

    if plan_id is None:
        empty_state(
            "No study plans generated yet.",
            "Create your first plan above.",
        )
        return

    plan = planner.get_plan(plan_id)
    if plan is None:
        st.error("Plan not found.")
        return

    sessions = planner.get_sessions(plan_id)
    stats = planner.get_completion_stats(plan_id)

    # Plan overview section
    study_plan_overview(plan, stats, sessions)

    # Historical plans
    all_plans = planner.get_plans()
    if len(all_plans) > 1:
        new_plan_id = plan_history_selector(all_plans, plan_id)
        if new_plan_id != plan_id:
            st.session_state["current_plan_id"] = new_plan_id
            st.rerun()

    section_divider()

    # Study timetable
    section_heading("Study Timetable")
    if not sessions:
        empty_state(
            "No sessions scheduled for this plan.",
        )
        return

    # Group by date
    by_date: dict[str, list[dict]] = {}
    for s in sessions:
        by_date.setdefault(s["scheduled_date"], []).append(s)

    for day in sorted(by_date.keys()):
        day_sessions = by_date[day]
        day_total = sum(s["duration_minutes"] for s in day_sessions)
        day_count = len(day_sessions)
        session_word = "session" if day_count == 1 else "sessions"
        with st.expander(
            f"{_day_label(day)} · {day_count} {session_word} · {day_total} min",
            expanded=False,
        ):
            for s in day_sessions:
                study_session_card_v2(s)

    section_divider()


# ----------------------------------------------------------------------
# Practice Tests page — Visual Redesign 2.0
# ----------------------------------------------------------------------
def practice_tests_page() -> None:
    """Practice Tests page — generate, take, and review quizzes."""
    page_header(
        "Practice Tests",
        "Evaluate your understanding with questions generated from your academic material.",
    )

    # Check for documents
    docs = list_documents(db_path=DB_PATH)
    if not docs:
        empty_state(
            "No documents uploaded yet.",
            "Upload academic documents in the Documents section before generating a test.",
        )
        if st.button(
            "Go to documents",
            key="empty_cta_goto_docs_quiz",
            icon=MATERIAL["documents"],
            type="primary",
        ):
            st.session_state["_navigate"] = "Documents"
            st.rerun()
        return

    quiz = QuizService(db_path=DB_PATH)

    # LLM availability
    if not quiz.llm.is_configured:
        st.warning(
            "OpenRouter API key is not configured. "
            "Set OPENROUTER_API_KEY in .env to generate AI-powered quizzes."
        )

    # --- Test generation form ---
    if not st.session_state.get("quiz_generated", False):
        section_heading("Generate Practice Test")
        form_result = quiz_generation_form(docs)
        section_divider()

        if form_result:
            if not quiz.llm.is_configured:
                st.error(
                    "Cannot generate a test: OpenRouter API key is not configured. "
                    "Set OPENROUTER_API_KEY in .env."
                )
            else:
                try:
                    request = QuizGenerationRequest(
                        document_id=form_result["document_id"],
                        topic=form_result["topic"],
                        num_questions=form_result["num_questions"],
                    )
                    with st.spinner("Generating questions from your documents..."):
                        result = quiz.generate_quiz(request)

                    topic = form_result["topic"]
                    doc_id = form_result["document_id"]
                    num_q = form_result["num_questions"]

                    title = (
                        f"{topic} - {num_q} Questions"
                        if topic
                        else f"Practice Test - {num_q} Questions"
                    )
                    if doc_id is not None:
                        title = f"{docs and [d['original_name'] for d in docs if d['id'] == doc_id][0]} - {title}"

                    quiz_id = quiz.save_quiz(
                        title=title,
                        document_id=doc_id,
                        topic=topic,
                        num_questions=num_q,
                        questions=result.questions,
                    )

                    attempt_id = quiz.create_attempt(quiz_id)
                    safe_questions = quiz.get_safe_questions(quiz_id)

                    st.session_state["quiz_generated"] = True
                    st.session_state["quiz_id"] = quiz_id
                    st.session_state["current_attempt_id"] = attempt_id
                    st.session_state["safe_questions"] = [
                        q.model_dump() for q in safe_questions
                    ]
                    st.session_state["quiz_submitted"] = False
                    st.session_state["quiz_result"] = None
                    st.success(
                        f"Test generated with {len(result.questions)} questions."
                    )
                    st.rerun()
                except NoContentError as exc:
                    st.error(str(exc))
                except LLMNotConfiguredError as exc:
                    st.error(str(exc))
                except QuizError as exc:
                    st.error(str(exc))
                except Exception as exc:
                    st.error(f"Unexpected error: {exc}")

    # --- Test interface / results ---
    if st.session_state.get("quiz_generated", False):
        quiz_id = st.session_state["quiz_id"]
        quiz_record = quiz.get_quiz(quiz_id)

        if quiz_record is None:
            st.error("Quiz not found.")
            st.session_state["quiz_generated"] = False
            st.rerun()

        section_heading(quiz_record["title"])
        st.caption(
            f"Topic: {quiz_record['topic'] or 'General'}  |  "
            f"Questions: {len(st.session_state['safe_questions'])}"
        )
        section_divider()

        if not st.session_state.get("quiz_submitted", False):
            # Taking the test
            section_heading("Answer the Questions")
            st.caption("Select one answer for each question, then submit.")

            answers: dict[int, str] = {}

            for q in st.session_state["safe_questions"]:
                quiz_question_card(q, answers, key_prefix="quiz_q")

            section_divider()

            submit = st.button(
                "Submit test",
                key="quiz_submit",
                icon=":material/check:",
                type="primary",
            )

            if submit:
                # Validate all answered
                missing = [qid for qid, ans in answers.items() if ans is None]
                if missing:
                    st.error(
                        f"Please answer all questions before submitting. "
                        f"Missing: {len(missing)} question(s)."
                    )
                else:
                    submission = QuizSubmission(
                        attempt_id=st.session_state["current_attempt_id"],
                        answers=answers,
                    )
                    try:
                        with st.spinner("Grading your test..."):
                            result = quiz.submit_attempt(
                                st.session_state["current_attempt_id"],
                                submission,
                            )
                        st.session_state["quiz_submitted"] = True
                        st.session_state["quiz_result"] = result.model_dump()
                        st.rerun()
                    except QuizError as exc:
                        st.error(str(exc))
                    except Exception as exc:
                        st.error(f"Grading error: {exc}")

        else:
            # Show results
            result = st.session_state.get("quiz_result")
            if result is None:
                st.error("No results available.")
                st.session_state["quiz_submitted"] = False
                st.rerun()

            section_heading("Test Results")
            quiz_result_summary(result)

            section_divider()
            section_heading("Question Review")

            for qr in result["question_results"]:
                quiz_question_review_card(qr)

            section_divider()

            if st.button(
                "Take another test",
                key="take_another_test",
                icon=":material/arrow_back:",
                type="secondary",
            ):
                st.session_state["quiz_generated"] = False
                st.session_state["quiz_id"] = None
                st.session_state["safe_questions"] = []
                st.session_state["current_attempt_id"] = None
                st.session_state["quiz_submitted"] = False
                st.session_state["quiz_result"] = None
                st.rerun()

    section_divider()

    # --- Previous attempts ---
    section_heading("Previous Attempts")
    all_quizzes = quiz.get_quizzes()
    if not all_quizzes:
        empty_state(
            "No previous attempts yet.",
            "Generate a practice test above and submit your answers to see results here.",
        )
        return

    # Recent attempts across every quiz, newest first (cap the list so the
    # page stays scannable; full history stays available under All Quizzes).
    recent_attempts: list[dict] = []
    for qrec in all_quizzes:
        for att in quiz.get_attempts(qrec["id"]):
            result = quiz.get_attempt_result(att["id"])
            recent_attempts.append(
                {
                    **att,
                    "attempt_id": att["id"],
                    "title": qrec["title"],
                    "topic": qrec.get("topic"),
                    "quiz_id": qrec["id"],
                    "correct_answers": (
                        result.correct_answers if result is not None else None
                    ),
                }
            )
    recent_attempts.sort(
        key=lambda a: str(a.get("attempted_at") or ""), reverse=True
    )
    if recent_attempts:
        for att in recent_attempts[:5]:
            quiz_attempt_card(att)
        if len(recent_attempts) > 5:
            st.caption(f"Showing 5 of {len(recent_attempts)} attempts.")
    else:
        empty_state(
            "No previous attempts yet.",
            "Generate a practice test above and submit your answers to see results here.",
        )
    section_divider()
    section_heading("All Quizzes")
    for qrec in all_quizzes:
        generated = _format_when(qrec.get("generated_at"), "%d %b %Y")
        attempts = quiz.get_attempts(qrec["id"])
        with st.expander(f"{qrec['title']} ({generated})"):
            meta_parts = [
                "<span><strong>Topic:</strong> "
                f"{html.escape(str(qrec.get('topic') or 'General'))}</span>",
                "<span><strong>Status:</strong> "
                f"{html.escape(str(qrec['status']))}</span>",
            ]
            if attempts:
                best = max(a["score"] for a in attempts)
                meta_parts.append(
                    f"<span><strong>Attempts:</strong> {len(attempts)}</span>"
                )
                meta_parts.append(
                    "<span><strong>Best score:</strong> "
                    f"{_pct(best)}</span>"
                )
            st.markdown(
                f'<div class="lv-expander-meta">{"".join(meta_parts)}</div>',
                unsafe_allow_html=True,
            )
            if attempts:
                for att in attempts:
                    c1, c2, c3 = st.columns([3, 1, 1], vertical_alignment="center")
                    with c1:
                        st.markdown(
                            f"**Attempt #{att['id']}** · "
                            f"{_format_when(att.get('attempted_at'))}"
                        )
                    with c2:
                        st.markdown(f"**{_pct(att.get('score'))}**")
                    with c3:
                        if st.button(
                            "Review",
                            key=f"rowbtn_review_all_{att['id']}",
                            icon=":material/visibility:",
                            type="secondary",
                        ):
                            attempt_result = quiz.get_attempt_result(att["id"])
                            if attempt_result:
                                st.session_state["quiz_generated"] = True
                                st.session_state["quiz_submitted"] = True
                                st.session_state["quiz_result"] = attempt_result.model_dump()
                                st.session_state["quiz_id"] = qrec["id"]
                                st.session_state["safe_questions"] = [
                                    q.model_dump() for q in quiz.get_safe_questions(qrec["id"])
                                ]
                                st.rerun()
            else:
                st.caption("No attempts yet.")


# ----------------------------------------------------------------------
# AI Chat page — Visual Redesign 2.0
# ----------------------------------------------------------------------
def chat_page() -> None:
    """AI Chat page — central agent-powered document Q&A."""
    page_header(
        "AI Chat",
        "Ask the Lab2Viva agent about your documents, study plan, quizzes, and progress.",
    )

    # Initialize conversation ID and agent
    if "conversation_id" not in st.session_state:
        st.session_state["conversation_id"] = str(uuid.uuid4())
    if "agent" not in st.session_state:
        st.session_state["agent"] = AgentOrchestrator(
            db_path=DB_PATH,
            conversation_id=st.session_state["conversation_id"],
        )
    if "agent_activity" not in st.session_state:
        st.session_state["agent_activity"] = []

    agent: AgentOrchestrator = st.session_state["agent"]

    # Suggested prompt chosen on the welcome screen (processed with the
    # regular chat input flow below).
    initial_prompt = st.session_state.pop("_suggested_prompt", None)

    # LLM availability
    if not agent.llm.is_configured:
        st.warning(
            "OpenRouter API key is not configured. "
            "Set OPENROUTER_API_KEY in .env to use the AI agent."
        )

    # Display conversation history
    if "messages" not in st.session_state:
        st.session_state["messages"] = agent.get_recent_messages()

    messages = st.session_state["messages"]

    # Welcome screen when no messages yet
    if not messages:
        chat_welcome_screen()
    else:
        for msg in messages:
            is_user = msg["role"] == "user"
            chat_message_card(msg, is_user=is_user)
            if not is_user and msg.get("sources"):
                with st.expander("Sources", expanded=False):
                    for src in msg["sources"]:
                        citation_card(src)

    # Agent activity display
    if st.session_state["agent_activity"]:
        st.markdown(
            '<div class="lv-suggest-label" style="margin-top:10px;">Agent activity</div>',
            unsafe_allow_html=True,
        )
        for entry in st.session_state["agent_activity"]:
            agent_activity_card(entry)

    # Clear conversation
    if st.button(
        "Clear conversation",
        key="clear_chat",
        icon=":material/delete:",
        type="secondary",
    ):
        agent.clear_conversation()
        st.session_state["messages"] = []
        st.session_state["agent_activity"] = []
        st.session_state["conversation_id"] = str(uuid.uuid4())
        st.session_state["agent"] = AgentOrchestrator(
            db_path=DB_PATH,
            conversation_id=st.session_state["conversation_id"],
        )
        st.rerun()

    # Chat input (typed message or suggested prompt from the welcome screen)
    prompt = st.chat_input("Ask anything about your studies...") or initial_prompt

    if prompt:
        if not agent.llm.is_configured:
            st.error(
                "Cannot use the agent: OpenRouter API key is not configured. "
                "Set OPENROUTER_API_KEY in .env."
            )
            return

        # Save user message
        agent.save_message("user", prompt)
        st.session_state["messages"].append({"role": "user", "content": prompt})

        with st.chat_message("user"):
            st.write(prompt)

        # Run the agent
        with st.chat_message("assistant"):
            with st.spinner("The Lab2Viva agent is working..."):
                try:
                    turn = agent.run(prompt)
                except LLMNotConfiguredError as exc:
                    st.error(str(exc))
                    return
                except OrchestratorError as exc:
                    st.error(str(exc))
                    return
                except Exception as exc:
                    st.error(f"Agent error: {type(exc).__name__}: {exc}")
                    return

            st.write(turn.response)

            # Build sources from the executor's source_map for display.
            sources = []
            for cite_id, src in agent.executor.source_map.items():
                content = src.get("content", "")
                sources.append(
                    {
                        "label": cite_id,
                        "filename": src.get("filename", "unknown document"),
                        "page_number": src.get("page_number"),
                        "source_location": src.get("source_location"),
                        "excerpt": content[:200]
                        + ("..." if len(content) > 200 else ""),
                    }
                )

            if sources:
                with st.expander("Sources", expanded=False):
                    for src in sources:
                        citation_card(src)

        # Save assistant message and activity
        st.session_state["messages"].append(
            {"role": "assistant", "content": turn.response, "sources": sources}
        )
        st.session_state["agent_activity"] = turn.activity
        st.rerun()


# ----------------------------------------------------------------------
# Empty state for unimplemented pages
# ----------------------------------------------------------------------
def unimplemented_state(page: str) -> None:
    page_header(page, "")
    empty_state(
        f"{page} is not yet implemented.",
        "This section will be available in a later stage.",
    )


def main() -> None:
    page_config()
    apply_theme()
    init_db()
    init_session()
    # sidebar() consumes any pending "_navigate" target exactly once.
    choice = sidebar()

    if choice == "Dashboard":
        dashboard()
    elif choice == "Documents":
        documents_page()
    elif choice == "AI Chat":
        chat_page()
    elif choice == "Study Planner":
        planner_page()
    elif choice == "Practice Tests":
        practice_tests_page()
    elif choice == "Progress":
        progress_page()
    else:
        unimplemented_state(choice)


if __name__ == "__main__":
    main()
