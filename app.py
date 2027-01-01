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
    CHAT_INPUT_PLACEHOLDER,
    page_header,
    section_heading,
    metric_card,
    metric_grid,
    empty_state,
    notice,
    notice_html,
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
    chat_assistant_header_html,
    chat_welcome_screen,
    agent_activity_card,
    agent_activity_panel,
    study_plan_overview,
    planner_empty_overview,
    study_session_card_v2,
    study_timetable,
    plan_form_card,
    plan_history_selector,
    quiz_generation_form,
    quiz_workspace_header,
    quiz_question_card,
    quiz_result_summary,
    quiz_question_review_card,
    progress_overview_card,
    quiz_performance_card,
    quiz_score_history_section,
    study_activity_timeline,
    topic_performance_panel,
    weak_topics_panel,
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
# Progress page — Visual Redesign 3.0
# ----------------------------------------------------------------------
def progress_page() -> None:
    """Progress page — academic performance analytics dashboard."""
    page_header(
        "Your Progress",
        "Track your study activity, evaluate your performance, and understand where to focus next.",
    )

    progress = ProgressService(db_path=DB_PATH)
    summary = progress.get_progress_summary()
    session_stats = summary.get("session_stats", {}) or {}
    quiz_stats = summary.get("quiz_stats", {}) or {}
    total_sessions = int(session_stats.get("total_sessions", 0) or 0)
    completed_total = int(session_stats.get("completed_sessions", 0) or 0)

    # Overview metrics
    section_heading("Overview")
    progress_overview_card(summary)
    section_divider()

    # Study activity — persisted completed sessions only (pending stays pending)
    section_heading(
        "Study Activity",
        "Your most recently completed study sessions, newest first.",
    )
    completed = progress.get_completed_sessions() if completed_total > 0 else []
    with st.container(key="lv_card_progress_activity"):
        if total_sessions == 0:
            empty_state(
                "No study history yet.",
                "Create a study plan in the Study Planner to schedule your first study sessions.",
                icon="calendar-days",
                inline=True,
            )
            if st.button(
                "Open Study Planner",
                key="empty_cta_progress_planner_new",
                icon=MATERIAL["planner"],
                type="primary",
            ):
                st.session_state["_navigate"] = "Study Planner"
                st.rerun()
        elif completed_total == 0 or not completed:
            empty_state(
                "No completed study sessions yet.",
                f"{total_sessions} scheduled session(s) are still pending. Mark sessions "
                "complete in the Study Planner to build your activity timeline.",
                icon="check-circle",
                inline=True,
            )
            if st.button(
                "Open Study Planner",
                key="empty_cta_progress_planner_pending",
                icon=MATERIAL["planner"],
                type="primary",
            ):
                st.session_state["_navigate"] = "Study Planner"
                st.rerun()
        else:
            study_activity_timeline(completed, total_count=completed_total)
    section_divider()

    # Quiz performance and chronological score history
    section_heading(
        "Quiz Performance",
        "Scores from recorded practice test attempts, with the graded score history.",
    )
    conn = get_connection(DB_PATH)
    try:
        rows = conn.execute(
            """
            SELECT attempted_at, score, total_questions
            FROM quiz_attempts
            ORDER BY attempted_at ASC, id ASC
            """
        ).fetchall()
        attempts = [dict(row) for row in rows]
    finally:
        conn.close()
    graded_attempts: list[dict] = []
    for attempt in attempts:
        try:
            graded_total = int(attempt.get("total_questions") or 0)
        except (TypeError, ValueError):
            graded_total = 0
        if graded_total > 0:
            graded_attempts.append(attempt)

    if int(quiz_stats.get("attempt_count", 0) or 0) == 0:
        with st.container(key="lv_card_progress_quiz_empty"):
            empty_state(
                "No quiz attempts yet.",
                "Generate and submit a practice test in Practice Tests to see your "
                "quiz performance and topic insights.",
                icon="quiz",
                inline=True,
            )
            if st.button(
                "Open Practice Tests",
                key="empty_cta_progress_quiz",
                icon=MATERIAL["practice"],
                type="primary",
            ):
                st.session_state["_navigate"] = "Practice Tests"
                st.rerun()
    else:
        quiz_performance_card(quiz_stats)
        if graded_attempts:
            quiz_score_history_section(graded_attempts)
        else:
            with st.container(key="lv_card_progress_chart_empty"):
                empty_state(
                    "No graded quiz attempts yet.",
                    "Recorded attempts appear here once a practice test is submitted "
                    "and graded.",
                    icon="chart",
                    inline=True,
                )
    section_divider()

    # Topic-wise performance
    section_heading(
        "Topic-wise Performance",
        "Accuracy by topic across graded practice test answers.",
    )
    performance = progress.get_topic_performance()
    if performance:
        topic_performance_panel(performance)
    else:
        with st.container(key="lv_card_progress_topics_empty"):
            empty_state(
                "No topic performance data yet.",
                "Topic accuracy appears after you answer at least two graded questions "
                "in a topic on practice tests.",
                icon="chart",
                inline=True,
            )
    section_divider()

    # Weak topics — existing below-50% rule with at least two answered questions
    section_heading(
        "Weak Topics",
        "Topics below 50% accuracy across at least two answered questions.",
    )
    weak_topics = summary.get("weak_topics", []) or []
    if weak_topics:
        weak_topics_panel(weak_topics)
    elif performance:
        with st.container(key="lv_card_progress_weak_empty"):
            empty_state(
                "No weak topics identified.",
                "Each topic with at least two answered questions is currently at 50% "
                "accuracy or above.",
                icon="target",
                inline=True,
            )
    else:
        with st.container(key="lv_card_progress_weak_empty"):
            empty_state(
                "No topics classified yet.",
                "Weak topics require at least two answered questions in a topic. Once "
                "graded attempts are recorded, topics below 50% accuracy will appear here.",
                icon="target",
                inline=True,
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
# Study Planner page — UI Rebuild 3.0
# ----------------------------------------------------------------------
def planner_page() -> None:
    """Study Planner page — AI-generated study schedules from uploaded documents."""
    page_header(
        "Study Planner",
        "Turn your academic material into a structured preparation schedule.",
    )

    planner = PlannerService(db_path=DB_PATH)
    docs = list_documents(db_path=DB_PATH)
    all_plans = planner.get_plans()

    plan_id = st.session_state.get("current_plan_id")
    plan_ids = {plan["id"] for plan in all_plans}
    if plan_id not in plan_ids:
        plan_id = all_plans[0]["id"] if all_plans else None
        st.session_state["current_plan_id"] = plan_id

    flash = st.session_state.pop("_planner_flash", None)
    if flash:
        notice(flash.get("kind", "success"), flash.get("title", ""), flash.get("message", ""))

    plan = planner.get_plan(plan_id) if plan_id is not None else None
    if plan is None:
        plan_id = None
        sessions: list[dict] = []
        stats: dict = {}
        is_historical = False
    else:
        sessions = planner.get_sessions(plan_id)
        stats = planner.get_completion_stats(plan_id)
        is_historical = bool(all_plans) and plan_id != all_plans[0]["id"]

    # Balanced workspace: countdown overview on the left, plan creation on the right.
    with st.container(key="lv_planner_cols"):
        overview_col, form_col = st.columns([1.04, 0.96], gap="medium")

    with overview_col:
        if plan is not None:
            study_plan_overview(plan, stats, sessions, is_historical=is_historical)
        else:
            planner_empty_overview()

    with form_col:
        if not docs:
            with st.container(key="lv_card_plan_nodocs"):
                st.markdown(
                    '<div class="lv-form-eyebrow">New plan</div>'
                    '<div class="lv-card-title">Add study material first</div>'
                    '<p class="lv-card-sub">Study plans are built from your uploaded '
                    "documents. Add a PDF, DOCX, or TXT file in Documents, then come "
                    "back to generate a schedule.</p>",
                    unsafe_allow_html=True,
                )
                if st.button(
                    "Go to documents",
                    key="empty_cta_goto_docs_planner",
                    icon=MATERIAL["documents"],
                    type="primary",
                ):
                    st.session_state["_navigate"] = "Documents"
                    st.rerun()
        else:
            if not planner.llm.is_configured:
                notice(
                    "warning",
                    "AI setup required for new plans",
                    "Add OPENROUTER_API_KEY to .env to generate study plans. "
                    "Existing plans remain available to view below.",
                )
            form_result = plan_form_card()
            if form_result:
                exam_date = form_result["exam_date"]
                daily_hours = form_result["daily_hours"]
                planner_instance = form_result["planner"]

                if exam_date is None:
                    st.error("Please select an exam or viva date.")
                elif exam_date <= date.today():
                    st.error("Exam date must be in the future.")
                elif not planner_instance.llm.is_configured:
                    st.error(
                        "Cannot generate a study plan: OpenRouter API key is not "
                        "configured. Set OPENROUTER_API_KEY in .env."
                    )
                else:
                    try:
                        chunks = planner_instance._get_all_chunks()
                        if not chunks:
                            st.error(
                                "No extracted content found. Upload and process "
                                "documents first."
                            )
                        else:
                            with st.spinner("Identifying key topics from your documents..."):
                                topics = planner_instance.extract_topics(chunks)
                            with st.spinner("Building a day-by-day study schedule..."):
                                schedule = planner_instance.generate_schedule(
                                    exam_date, daily_hours, topics
                                )
                            try:
                                new_plan_id = planner_instance.save_plan(
                                    exam_date, daily_hours, schedule["sessions"]
                                )
                            except Exception as db_exc:
                                st.error(f"Could not save the study plan: {db_exc}")
                            else:
                                st.session_state["current_plan_id"] = new_plan_id
                                st.session_state["_planner_flash"] = {
                                    "kind": "success",
                                    "title": "Study plan created",
                                    "message": (
                                        f"{schedule['session_count']} sessions scheduled "
                                        f"across {schedule['available_days']} day(s) from "
                                        f"{len(topics)} topics. Your countdown and timetable "
                                        "are ready below."
                                    ),
                                }
                                st.rerun()
                    except NoChunksError as exc:
                        st.error(str(exc))
                    except LLMNotConfiguredError as exc:
                        st.error(str(exc))
                    except PlannerError as exc:
                        st.error(str(exc))
                    except Exception as exc:
                        st.error(f"Unexpected error while generating the plan: {exc}")

    if plan is None:
        return

    # Plan history (read-only selection; never edits or deletes the latest plan).
    all_plans = planner.get_plans()
    if all_plans:
        selected_plan_id = plan_history_selector(all_plans, plan_id)
        if selected_plan_id is not None and selected_plan_id != plan_id:
            st.session_state["current_plan_id"] = selected_plan_id
            st.rerun()

    section_divider()
    section_heading(
        "Study timetable",
        "Your schedule in chronological order. Open a day to review sessions and mark them complete.",
    )
    if not sessions:
        empty_state(
            "No sessions scheduled for this plan.",
            "Regenerate the plan or adjust your daily study hours.",
            icon="calendar-days",
        )
        return

    total_sessions = int(stats.get("total_sessions", 0) or 0)
    completed_sessions = int(stats.get("completed_sessions", 0) or 0)
    if total_sessions > 0 and completed_sessions >= total_sessions:
        notice(
            "success",
            "All sessions completed",
            "Every session in this plan has been marked complete. Your progress is saved.",
        )
    study_timetable(sessions)


# ----------------------------------------------------------------------
# Practice Tests page — Visual Redesign 3.0
# ----------------------------------------------------------------------
def _reset_quiz_session_state() -> None:
    """Clear the active practice test presentation state (no database writes)."""
    st.session_state["quiz_generated"] = False
    st.session_state["quiz_id"] = None
    st.session_state["safe_questions"] = []
    st.session_state["current_attempt_id"] = None
    st.session_state["quiz_submitted"] = False
    st.session_state["quiz_result"] = None
    st.session_state["quiz_answers"] = {}
    for key in list(st.session_state.keys()):
        if str(key).startswith("quiz_q_"):
            del st.session_state[key]


def _collect_attempt_history(quiz: QuizService) -> tuple[list[dict], list[dict]]:
    """Return (attempts newest first, generated quizzes with no attempts)."""
    all_quizzes = quiz.get_quizzes()
    attempts: list[dict] = []
    unattempted: list[dict] = []
    for qrec in all_quizzes:
        quiz_attempts = quiz.get_attempts(qrec["id"])
        if not quiz_attempts:
            unattempted.append(qrec)
            continue
        for att in quiz_attempts:
            try:
                total_questions = int(att.get("total_questions") or 0)
            except (TypeError, ValueError):
                total_questions = 0
            result = (
                quiz.get_attempt_result(att["id"]) if total_questions > 0 else None
            )
            attempts.append(
                {
                    **att,
                    "attempt_id": att["id"],
                    "title": qrec.get("title") or "Practice test",
                    "topic": qrec.get("topic"),
                    "quiz_id": qrec["id"],
                    "correct_answers": (
                        result.correct_answers if result is not None else None
                    ),
                }
            )
    attempts.sort(
        key=lambda a: (
            str(a.get("attempted_at") or ""),
            int(a.get("attempt_id") or 0),
        ),
        reverse=True,
    )
    return attempts, unattempted


def _unattempted_quizzes_html(quizzes: list[dict]) -> str:
    """Return compact rows for generated tests that have no attempts yet."""
    rows: list[str] = []
    for qrec in quizzes:
        title = html.escape(str(qrec.get("title") or "Practice test"))
        meta_bits: list[str] = []
        if qrec.get("topic"):
            meta_bits.append(html.escape(str(qrec.get("topic"))))
        generated = _format_when(qrec.get("generated_at"), "%d %b %Y")
        if generated:
            meta_bits.append(f"Generated {html.escape(generated)}")
        meta_bits.append("Not attempted yet")
        rows.append(
            '<div class="lv-history-untried-row">'
            f'<span class="lv-history-untried-title">{title}</span>'
            f'<span class="lv-history-untried-meta">{" · ".join(meta_bits)}</span>'
            "</div>"
        )
    return (
        '<div class="lv-history-untried">'
        '<div class="lv-history-untried-label">Generated tests with no attempts</div>'
        f'{"".join(rows)}</div>'
    )


def _render_quiz_review(quiz: QuizService, attempt_id: object) -> None:
    """Render a saved attempt in read-only review, leaving active tests intact."""
    result = quiz.get_attempt_result(attempt_id) if attempt_id is not None else None
    if result is None:
        st.session_state["review_attempt_id"] = None
        st.session_state["quiz_flash"] = {
            "kind": "danger",
            "title": "Attempt unavailable",
            "message": "That saved attempt could not be loaded. It may have been removed.",
        }
        st.rerun()
        return

    quiz_record = quiz.get_quiz(result.quiz_id) or {
        "title": "Practice test",
        "topic": None,
    }
    questions = [q.model_dump() for q in quiz.get_safe_questions(result.quiz_id)]
    question_by_id = {q.get("id"): q for q in questions}
    number_by_id = {q.get("id"): i for i, q in enumerate(questions, start=1)}

    with st.container(
        horizontal=True,
        key="lv_quiz_review_bar",
        vertical_alignment="center",
        gap="small",
    ):
        st.markdown(
            notice_html(
                "info",
                "Reviewing a saved attempt",
                "Your current test, answers, and latest results are unchanged.",
            ),
            unsafe_allow_html=True,
        )
        if st.button(
            "Close review",
            key="close_review_top",
            icon=":material/close:",
            type="secondary",
        ):
            st.session_state["review_attempt_id"] = None
            st.rerun()

    quiz_result_summary(result.model_dump(), quiz_record=quiz_record, reviewing=True)
    section_heading(
        "Question Review",
        "Your answer, the correct answer, explanations, and source references for this saved attempt.",
    )
    with st.container(key="lv_quiz_review_list"):
        for idx, qr in enumerate(result.question_results, start=1):
            qid = qr.get("question_id")
            quiz_question_review_card(
                qr,
                question=question_by_id.get(qid),
                number=number_by_id.get(qid, idx),
            )
    section_divider()
    if st.button(
        "Back to Practice Tests",
        key="close_review_bottom",
        icon=":material/arrow_back:",
        type="secondary",
    ):
        st.session_state["review_attempt_id"] = None
        st.rerun()


def practice_tests_page() -> None:
    """Practice Tests page — generate, take, and review quizzes."""
    page_header(
        "Practice Tests",
        "Evaluate your understanding with questions generated from your academic material.",
    )

    flash = st.session_state.pop("quiz_flash", None)
    if flash:
        notice(
            flash.get("kind", "info"),
            flash.get("title", ""),
            flash.get("message", ""),
        )

    # Documents are required before a test can be generated
    docs = list_documents(db_path=DB_PATH)
    if not docs:
        with st.container(key="lv_card_quiz_nodocs"):
            empty_state(
                "No documents uploaded yet.",
                "Upload academic documents in the Documents section before generating a practice test.",
                icon="documents",
                inline=True,
            )
            if st.button(
                "Go to Documents",
                key="empty_cta_goto_docs_quiz",
                icon=MATERIAL["documents"],
                type="primary",
            ):
                st.session_state["_navigate"] = "Documents"
                st.rerun()
        return

    quiz = QuizService(db_path=DB_PATH)

    # Saved-attempt review (read-only; never overwrites the active test state)
    review_attempt_id = st.session_state.get("review_attempt_id")
    if review_attempt_id is not None:
        _render_quiz_review(quiz, review_attempt_id)
        return

    # ------------------------------------------------------------------
    # Generator or active test workspace
    # ------------------------------------------------------------------
    if not st.session_state.get("quiz_generated", False):
        section_heading(
            "Generate a Practice Test",
            "Build a multiple-choice test from your indexed documents.",
        )
        if not quiz.llm.is_configured:
            notice(
                "warning",
                "AI setup required to generate tests",
                "Add OPENROUTER_API_KEY to .env to generate AI-powered practice tests. "
                "Saved attempts remain available to review below.",
            )
        form_result = quiz_generation_form(docs)
        if form_result:
            if not quiz.llm.is_configured:
                notice(
                    "danger",
                    "Cannot generate a test",
                    "OpenRouter API key is not configured. Set OPENROUTER_API_KEY in .env, then try again.",
                )
            elif not (3 <= int(form_result["num_questions"]) <= 10):
                notice(
                    "danger",
                    "Invalid question count",
                    "Choose between 3 and 10 questions, then generate the test again.",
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
                    if not result.questions:
                        notice(
                            "danger",
                            "No questions were generated",
                            "The selected material did not produce usable questions. Try another document, topic, or question count.",
                        )
                    else:
                        topic = form_result["topic"]
                        doc_id = form_result["document_id"]
                        num_q = form_result["num_questions"]
                        title = (
                            f"{topic} - {num_q} Questions"
                            if topic
                            else f"Practice Test - {num_q} Questions"
                        )
                        if doc_id is not None:
                            doc_name = next(
                                (
                                    d["original_name"]
                                    for d in docs
                                    if d["id"] == doc_id
                                ),
                                None,
                            )
                            if doc_name:
                                title = f"{doc_name} - {title}"
                        quiz_id = quiz.save_quiz(
                            title=title,
                            document_id=doc_id,
                            topic=topic,
                            num_questions=num_q,
                            questions=result.questions,
                        )
                        attempt_id = quiz.create_attempt(quiz_id)
                        safe_questions = quiz.get_safe_questions(quiz_id)
                        if not safe_questions:
                            notice(
                                "danger",
                                "No questions are available for this test",
                                "The test was saved without usable questions. Generate a new test to continue.",
                            )
                        else:
                            _reset_quiz_session_state()
                            st.session_state["quiz_generated"] = True
                            st.session_state["quiz_id"] = quiz_id
                            st.session_state["current_attempt_id"] = attempt_id
                            st.session_state["safe_questions"] = [
                                q.model_dump() for q in safe_questions
                            ]
                            st.session_state["quiz_submitted"] = False
                            st.session_state["quiz_result"] = None
                            st.session_state["quiz_flash"] = {
                                "kind": "success",
                                "title": "Practice test ready",
                                "message": (
                                    f"{len(result.questions)} questions generated. "
                                    "Select one answer for each question, then submit "
                                    "when you are ready."
                                ),
                            }
                            st.rerun()
                except NoContentError as exc:
                    notice("danger", "No content available for this test", str(exc))
                except LLMNotConfiguredError as exc:
                    notice("danger", "AI setup required", str(exc))
                except QuizError as exc:
                    notice("danger", "Test generation failed", str(exc))
                except Exception as exc:
                    notice(
                        "danger",
                        "Unexpected error while generating the test",
                        str(exc),
                    )

    if st.session_state.get("quiz_generated", False):
        quiz_id = st.session_state.get("quiz_id")
        quiz_record = quiz.get_quiz(quiz_id) if quiz_id is not None else None
        if quiz_record is None:
            _reset_quiz_session_state()
            st.session_state["quiz_flash"] = {
                "kind": "danger",
                "title": "Practice test not found",
                "message": "That practice test is no longer available. Generate a new test to continue.",
            }
            st.rerun()

        safe_questions = st.session_state.get("safe_questions") or []
        attempt_id = st.session_state.get("current_attempt_id")

        if not safe_questions:
            with st.container(key="lv_card_quiz_error"):
                empty_state(
                    "No questions are available for this test.",
                    "Return to the generator and create a new practice test.",
                    icon="alert",
                    inline=True,
                )
                if st.button(
                    "Start a New Test",
                    key="empty_cta_quiz_new_questions",
                    icon=":material/add:",
                    type="primary",
                ):
                    _reset_quiz_session_state()
                    st.rerun()
        elif not st.session_state.get("quiz_submitted", False):
            if attempt_id is None:
                with st.container(key="lv_card_quiz_error"):
                    empty_state(
                        "This test attempt is no longer available.",
                        "Your answers can no longer be submitted. Start a new test, or review saved attempts below.",
                        icon="alert",
                        inline=True,
                    )
                    if st.button(
                        "Start a New Test",
                        key="empty_cta_quiz_new_attempt",
                        icon=":material/add:",
                        type="primary",
                    ):
                        _reset_quiz_session_state()
                        st.rerun()
            else:
                # Restore persisted selections into the native radio widgets when
                # they were unmounted (for example while reviewing a saved attempt).
                saved_answers = st.session_state.get("quiz_answers") or {}
                for q in safe_questions:
                    qid = q.get("id")
                    state_key = f"quiz_q_{qid}"
                    if state_key not in st.session_state:
                        saved = saved_answers.get(qid)
                        if saved in {"A", "B", "C", "D"}:
                            st.session_state[state_key] = saved

                current: dict = {}
                for q in safe_questions:
                    qid = q.get("id")
                    value = st.session_state.get(f"quiz_q_{qid}")
                    if value in {"A", "B", "C", "D"}:
                        current[qid] = value
                quiz_workspace_header(
                    quiz_record,
                    safe_questions,
                    current,
                    attempt_id=attempt_id,
                )
                section_heading(
                    "Questions",
                    "Choose one answer for each question. Your selections are kept while you work.",
                )
                total = len(safe_questions)
                answers: dict = {}
                for idx, q in enumerate(safe_questions, start=1):
                    quiz_question_card(
                        q,
                        answers,
                        key_prefix="quiz_q",
                        number=idx,
                        total=total,
                    )
                st.session_state["quiz_answers"] = {
                    qid: value
                    for qid, value in answers.items()
                    if value in {"A", "B", "C", "D"}
                }

                valid_options = {"A", "B", "C", "D"}
                answered = sum(
                    1
                    for value in answers.values()
                    if value in valid_options
                )
                unanswered_numbers = [
                    idx
                    for idx, q in enumerate(safe_questions, start=1)
                    if answers.get(q.get("id")) in (None, "")
                ]
                invalid_numbers = [
                    idx
                    for idx, q in enumerate(safe_questions, start=1)
                    if answers.get(q.get("id")) not in (None, "")
                    and answers.get(q.get("id")) not in valid_options
                ]

                section_divider()
                with st.container(
                    horizontal=True,
                    key="lv_quiz_submit_bar",
                    vertical_alignment="center",
                    gap="medium",
                ):
                    if unanswered_numbers:
                        noun = "Question" if len(unanswered_numbers) == 1 else "Questions"
                        submit_copy = (
                            '<div class="lv-quiz-submit-copy">'
                            f"<b>{answered} of {total} answered</b>"
                            f"<span>Unanswered: {noun} "
                            f"{', '.join(str(n) for n in unanswered_numbers)}</span>"
                            "</div>"
                        )
                    elif invalid_numbers:
                        submit_copy = (
                            '<div class="lv-quiz-submit-copy">'
                            f"<b>{answered} of {total} answered</b>"
                            "<span>One selection is invalid — choose an option again.</span>"
                            "</div>"
                        )
                    else:
                        submit_copy = (
                            '<div class="lv-quiz-submit-copy">'
                            f"<b>All {total} questions answered</b>"
                            "<span>Submit when you are ready to grade this test.</span>"
                            "</div>"
                        )
                    st.markdown(submit_copy, unsafe_allow_html=True)
                    submit = st.button(
                        "Submit Test",
                        key="quiz_submit",
                        icon=":material/check:",
                        type="primary",
                    )

                if submit:
                    if st.session_state.get("quiz_submitted", False):
                        # Never grade the same attempt twice.
                        st.rerun()
                    elif unanswered_numbers:
                        listed = ", ".join(
                            f"Question {n}" for n in unanswered_numbers
                        )
                        notice(
                            "danger",
                            "Answer every question before submitting",
                            f"Still unanswered: {listed}. Your selections are kept — "
                            "answer the remaining question(s) and submit again.",
                        )
                    elif invalid_numbers:
                        listed = ", ".join(
                            f"Question {n}" for n in invalid_numbers
                        )
                        notice(
                            "danger",
                            "Invalid answer selection",
                            f"{listed} did not contain a valid option (A–D). "
                            "Choose an answer again and resubmit.",
                        )
                    else:
                        submission_answers = {
                            q.get("id"): answers[q.get("id")]
                            for q in safe_questions
                        }
                        submission = QuizSubmission(
                            attempt_id=attempt_id,
                            answers=submission_answers,
                        )
                        try:
                            with st.spinner("Grading your test..."):
                                result = quiz.submit_attempt(
                                    attempt_id, submission
                                )
                            st.session_state["quiz_submitted"] = True
                            st.session_state["quiz_result"] = result.model_dump()
                            st.session_state["quiz_flash"] = {
                                "kind": "success",
                                "title": "Test submitted",
                                "message": (
                                    f"Graded {result.correct_answers} of "
                                    f"{result.total_questions} answers correctly "
                                    f"({_pct(result.score_percentage)})."
                                ),
                            }
                            st.rerun()
                        except QuizError as exc:
                            notice("danger", "Could not grade this attempt", str(exc))
                        except Exception as exc:
                            notice("danger", "Unexpected grading error", str(exc))
        else:
            result = st.session_state.get("quiz_result")
            if result is None:
                st.session_state["quiz_submitted"] = False
                st.rerun()
            quiz_result_summary(result, quiz_record=quiz_record)
            section_heading(
                "Question Review",
                "Every question with your answer, the correct answer, and an explanation when available.",
            )
            question_by_id = {q.get("id"): q for q in safe_questions}
            number_by_id = {
                q.get("id"): i for i, q in enumerate(safe_questions, start=1)
            }
            with st.container(key="lv_quiz_review_list"):
                for idx, qr in enumerate(
                    result.get("question_results") or [], start=1
                ):
                    qid = qr.get("question_id")
                    quiz_question_review_card(
                        qr,
                        question=question_by_id.get(qid),
                        number=number_by_id.get(qid, idx),
                    )
            section_divider()
            with st.container(
                horizontal=True,
                key="lv_quiz_result_actions",
                vertical_alignment="center",
                gap="medium",
            ):
                st.markdown(
                    '<div class="lv-quiz-submit-copy">'
                    "<b>Attempt saved</b>"
                    "<span>You can revisit this attempt at any time from the history below.</span>"
                    "</div>",
                    unsafe_allow_html=True,
                )
                if st.button(
                    "Take Another Test",
                    key="take_another_test",
                    icon=":material/arrow_back:",
                    type="secondary",
                ):
                    _reset_quiz_session_state()
                    st.rerun()

    # ------------------------------------------------------------------
    # Saved attempt history (one consolidated, newest-first list)
    # ------------------------------------------------------------------
    section_divider()
    section_heading(
        "Test History",
        "Every saved attempt, newest first. Reviewing a saved attempt leaves an active test unchanged.",
    )
    attempts_history, unattempted = _collect_attempt_history(quiz)
    if not attempts_history and not unattempted:
        with st.container(key="lv_card_quiz_history"):
            empty_state(
                "No practice tests yet.",
                "Generate a practice test above and submit your answers to see your score history here.",
                icon="history",
                inline=True,
            )
        return

    with st.container(key="lv_card_quiz_history"):
        if attempts_history:
            for att in attempts_history:
                quiz_attempt_card(att)
        else:
            empty_state(
                "No attempts yet.",
                "Generated tests will appear here after you submit them for grading.",
                icon="history",
                inline=True,
            )
        if unattempted:
            st.markdown(
                _unattempted_quizzes_html(unattempted), unsafe_allow_html=True
            )


# ----------------------------------------------------------------------
# AI Chat page — UI Rebuild 3.0
# ----------------------------------------------------------------------
def chat_page() -> None:
    """AI Chat page — conversational workspace backed by the Lab2Viva agent."""
    page_header(
        "AI Chat",
        "Ask about your academic material, plan your preparation, and check your progress.",
    )

    # Conversation-scoped state (preserved exactly: one conversation per session).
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
    configured = bool(agent.llm.is_configured)

    # Suggested prompt chosen on the welcome screen (processed through the
    # regular chat submission flow below).
    initial_prompt = st.session_state.pop("_suggested_prompt", None)

    if "messages" not in st.session_state:
        st.session_state["messages"] = agent.get_recent_messages()
    messages = st.session_state["messages"]

    # Compact setup notice instead of an oversized warning banner.
    chat_notice = st.session_state.pop("_chat_notice", None)
    if not configured:
        notice(
            "warning",
            "AI setup required",
            chat_notice
            or "Add OPENROUTER_API_KEY to your .env file to enable AI answers. "
            "Suggested prompts and your conversation history remain available.",
        )
    elif chat_notice:
        notice("warning", "Message not sent", chat_notice)

    # Toolbar: conversation meta + clear action (current conversation only).
    if messages:
        with st.container(
            horizontal=True,
            key="lv_chat_toolbar",
            vertical_alignment="center",
        ):
            st.markdown(
                '<div class="lv-chat-toolbar-meta">'
                f'{svg_icon("chat", 15)}<span>Current conversation</span>'
                f'<span class="lv-chat-count">{len(messages)} '
                f'message{"s" if len(messages) != 1 else ""}</span>'
                "</div>",
                unsafe_allow_html=True,
            )
            if st.button(
                "Clear conversation",
                key="clear_chat",
                icon=MATERIAL["delete"],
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

    # Conversation thread (welcome screen when there are no messages yet).
    if not messages:
        chat_welcome_screen()
    else:
        with st.container(key="lv_chat_thread"):
            for index, msg in enumerate(messages):
                is_user = msg.get("role") == "user"
                chat_message_card(msg, is_user=is_user, index=index)
                if not is_user and msg.get("sources"):
                    sources = msg.get("sources") or []
                    with st.container(key=f"lv_chat_sources_{index}"):
                        with st.expander(
                            f"Sources · {len(sources)}", expanded=False
                        ):
                            for src in sources:
                                citation_card(src)
        if st.session_state["agent_activity"]:
            agent_activity_panel(st.session_state["agent_activity"])

    # Genuine bottom composer (typed message or suggested prompt from welcome).
    prompt = (
        st.chat_input(CHAT_INPUT_PLACEHOLDER, submit_mode="disable")
        or initial_prompt
    )

    if prompt:
        if not configured:
            # No LLM call and nothing persisted without an API key.
            st.session_state["_chat_notice"] = (
                "No request was sent. Add OPENROUTER_API_KEY to your .env file, "
                "then try again."
            )
            st.rerun()
            return

        # Show the user's turn immediately and clear stale activity.
        st.session_state["agent_activity"] = []
        st.session_state["messages"].append({"role": "user", "content": prompt})
        user_index = len(st.session_state["messages"]) - 1

        with st.container(key="lv_chat_thread_live"):
            chat_message_card({"content": prompt}, is_user=True, index=user_index)
            with st.container(key="lv_chat_assistant_live"):
                st.markdown(chat_assistant_header_html(), unsafe_allow_html=True)

                # Only surface activity and sources produced by THIS turn.
                before_activity = len(agent.executor.activity)
                before_sources = len(agent.executor.source_map)

                with st.spinner("Reviewing your material and preparing a response..."):
                    try:
                        # agent.run() persists both the user message and the reply.
                        turn = agent.run(prompt)
                    except LLMNotConfiguredError as exc:
                        notice("danger", "The assistant could not answer", str(exc))
                        return
                    except OrchestratorError as exc:
                        notice("danger", "The assistant could not answer", str(exc))
                        return
                    except Exception as exc:
                        notice(
                            "danger",
                            "The assistant could not answer",
                            f"{type(exc).__name__}: {exc}",
                        )
                        return

                new_activity = list(turn.activity[before_activity:])
                sources = []
                for cite_id, src in list(agent.executor.source_map.items())[
                    before_sources:
                ]:
                    content = src.get("content", "") or ""
                    sources.append(
                        {
                            "label": cite_id,
                            "filename": src.get("filename", "unknown document"),
                            "page_number": src.get("page_number"),
                            "source_location": src.get("source_location"),
                            "chunk_index": src.get("chunk_index"),
                            "excerpt": content[:220]
                            + ("..." if len(content) > 220 else ""),
                        }
                    )

        # Persist assistant metadata in session state and refresh once.
        st.session_state["messages"].append(
            {"role": "assistant", "content": turn.response, "sources": sources}
        )
        st.session_state["agent_activity"] = new_activity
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
