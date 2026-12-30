"""Lab2Viva shared UI components — UI Rebuild 3.0 (Burgundy + Stone).

Presentation-only building blocks shared by the six pages.  Every component
renders through the class names defined in :mod:`lab2viva.ui.styles` and the
icons from :mod:`lab2viva.ui.icons`.  All dynamic text is HTML-escaped.

No business logic lives here: components may trigger the same existing
service calls the pages used before (completing a session, reviewing a quiz
attempt) but never change persistence, schemas, or calculations.
"""

from __future__ import annotations

import html
import os
from datetime import date, datetime

import streamlit as st

from lab2viva.database import DB_PATH
from lab2viva.services.planner_service import PlannerService
from lab2viva.ui.icons import MATERIAL, svg_icon
from lab2viva.ui.layout import header
from lab2viva.ui.layout import section_heading as _layout_section_heading


# ----------------------------------------------------------------------
# Small helpers
# ----------------------------------------------------------------------
def _esc(value: object) -> str:
    """Escape any dynamic value for safe interpolation into HTML."""
    if value is None:
        return ""
    return html.escape(str(value), quote=True)


def _fmt_pct(value: object, fallback: str = "—") -> str:
    """Format a numeric percentage without noisy trailing ``.0``."""
    if value is None:
        return fallback
    try:
        number = float(value)
    except (TypeError, ValueError):
        return fallback
    if abs(number - round(number)) < 0.05:
        return f"{int(round(number))}%"
    return f"{number:.1f}%"


def _as_float(value: object, default: float = 0.0) -> float:
    try:
        return float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return default


def _parse_date(value: object) -> date | None:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if not value:
        return None
    try:
        return date.fromisoformat(str(value)[:10])
    except ValueError:
        return None


def _format_date(value: object, fmt: str = "%d %b %Y", fallback: str = "—") -> str:
    parsed = _parse_date(value)
    if parsed is not None:
        return parsed.strftime(fmt)
    return str(value) if value else fallback


def _format_datetime(value: object) -> str:
    if not value:
        return ""
    text = str(value)
    try:
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
        return parsed.strftime("%d %b %Y, %H:%M")
    except ValueError:
        return text[:16]


def format_file_size(size_bytes: object) -> str:
    """Format a byte count in human-readable form."""
    if size_bytes is None:
        return "—"
    try:
        size = int(size_bytes)
    except (TypeError, ValueError):
        return "—"
    if size < 0:
        return "—"
    if size < 1024:
        return f"{size} B"
    if size < 1024 * 1024:
        return f"{size / 1024:.1f} KB"
    return f"{size / (1024 * 1024):.1f} MB"


# ----------------------------------------------------------------------
# Chips, badges, progress
# ----------------------------------------------------------------------
_STATUS_TONES: dict[str, str] = {
    "processed": "success",
    "indexed": "success",
    "completed": "success",
    "complete": "success",
    "done": "success",
    "active": "success",
    "ok": "success",
    "ready": "success",
    "correct": "success",
    "failed": "danger",
    "error": "danger",
    "incorrect": "danger",
    "weak": "danger",
    "pending": "neutral",
    "not indexed": "neutral",
    "not_indexed": "neutral",
    "queued": "neutral",
    "low": "neutral",
    "unknown": "neutral",
    "processing": "accent",
    "chunked": "accent",
    "high": "accent",
    "medium": "warning",
    "warning": "warning",
    "partial": "warning",
}


def _tone_for(status: object) -> str:
    return _STATUS_TONES.get(str(status or "").strip().lower(), "neutral")


def _label_for(status: object) -> str:
    text = str(status or "unknown").replace("_", " ").strip()
    if not text:
        return "Unknown"
    return text[:1].upper() + text[1:]


def chip(
    label: object,
    tone: str = "neutral",
    *,
    dot: bool = True,
    icon: str | None = None,
) -> str:
    """Return an inline status chip (HTML string)."""
    marker = svg_icon(icon, 13) if icon else ('<span class="lv-chip-dot"></span>' if dot else "")
    return (
        f'<span class="lv-chip lv-chip--{tone}">{marker}'
        f"<span>{_esc(label)}</span></span>"
    )


def status_tone(value: object) -> str:
    """Public helper returning the semantic tone used for a status value."""
    return _tone_for(value)


def status_badge(value: str) -> None:
    """Render a status value as a warm semantic badge."""
    st.markdown(
        chip(_label_for(value), _tone_for(value)),
        unsafe_allow_html=True,
    )


def progress_bar_html(percent: object, *, aria_label: str = "Progress") -> str:
    """Return the HTML for a slim, accessible progress indicator."""
    pct = max(0.0, min(100.0, _as_float(percent, 0.0)))
    return (
        f'<div class="lv-progress" role="progressbar" aria-label="{_esc(aria_label)}" '
        f'aria-valuemin="0" aria-valuemax="100" aria-valuenow="{pct:.0f}">'
        f'<span style="width:{pct:.1f}%"></span></div>'
    )


def progress_bar(percent: object) -> None:
    """Render a slim progress indicator."""
    st.markdown(progress_bar_html(percent), unsafe_allow_html=True)


# ----------------------------------------------------------------------
# Page & section headers
# ----------------------------------------------------------------------
def page_header(
    title: str,
    description: str = "",
    *,
    eyebrow: str | None = None,
    meta: str | None = None,
    meta_icon: str = "calendar",
) -> None:
    """Render the standard page header."""
    header(
        title,
        description,
        eyebrow=eyebrow,
        meta=meta,
        meta_icon=meta_icon,
    )


def section_heading(text: str, sub: str | None = None) -> None:
    """Render a section heading with an optional supporting line."""
    _layout_section_heading(text, sub)


# ----------------------------------------------------------------------
# Metric cards
# ----------------------------------------------------------------------
def metric_card_html(
    label: str,
    value: object,
    help_text: str | None = None,
    icon: str | None = None,
) -> str:
    icon_name = icon or "chart"
    help_html = (
        f'<div class="lv-metric-help">{_esc(help_text)}</div>' if help_text else ""
    )
    return (
        '<div class="lv-metric-card">'
        '<div class="lv-metric-head">'
        f'<span class="lv-metric-icon">{svg_icon(icon_name, 17)}</span>'
        f'<span class="lv-metric-label">{_esc(label)}</span>'
        "</div>"
        f'<div class="lv-metric-value">{_esc(value)}</div>'
        f"{help_html}"
        "</div>"
    )


def metric_card(
    label: str,
    value: str,
    help_text: str | None = None,
    icon: str | None = None,
) -> None:
    """Render a single metric card."""
    st.markdown(metric_card_html(label, value, help_text, icon), unsafe_allow_html=True)


def metric_grid(metrics: list[dict], columns: int = 5) -> None:
    """Render a responsive grid of metric cards.

    Each entry is a dict with ``label``, ``value`` and optional ``help``
    (or ``help_text``) and ``icon`` keys.
    """
    cards: list[str] = []
    for item in metrics:
        cards.append(
            metric_card_html(
                item.get("label", ""),
                item.get("value", "—"),
                item.get("help", item.get("help_text")),
                item.get("icon"),
            )
        )
    cols_class = f" lv-cols-{columns}" if columns in (3, 4, 5) else ""
    st.markdown(
        f'<div class="lv-metric-grid{cols_class}">{"".join(cards)}</div>',
        unsafe_allow_html=True,
    )


# ----------------------------------------------------------------------
# Empty states
# ----------------------------------------------------------------------
def empty_state(
    message: str,
    subtext: str | None = None,
    *,
    icon: str = "inbox",
    action_html: str | None = None,
    inline: bool = False,
) -> None:
    """Render a compact, icon-led empty state."""
    classes = "lv-empty lv-empty--inline" if inline else "lv-empty"
    sub_html = f'<p class="lv-empty-text">{_esc(subtext)}</p>' if subtext else ""
    action_block = (
        f'<div class="lv-empty-actions">{action_html}</div>' if action_html else ""
    )
    st.markdown(
        f'<div class="{classes}">'
        f'<span class="lv-empty-icon">{svg_icon(icon, 22)}</span>'
        f'<div class="lv-empty-title">{_esc(message)}</div>'
        f"{sub_html}{action_block}</div>",
        unsafe_allow_html=True,
    )


# ----------------------------------------------------------------------
# Study sessions
# ----------------------------------------------------------------------
def _priority_chip(priority: object) -> str:
    if not priority:
        return ""
    key = str(priority).strip().lower()
    return chip(f"{_label_for(key)} priority", _tone_for(key), dot=False)


def study_session_card_html(session: dict) -> str:
    """Return the HTML for one upcoming/planned study session."""
    scheduled = session.get("scheduled_date")
    parsed = _parse_date(scheduled)
    day_txt = parsed.strftime("%d") if parsed else "—"
    month_txt = parsed.strftime("%b").upper() if parsed else ""
    topic = _esc(session.get("topic") or "Untitled session")
    duration = session.get("duration_minutes")
    duration_txt = f"{int(duration)} min" if duration not in (None, "") else ""
    date_txt = _format_date(scheduled, "%a, %d %b %Y", "") if scheduled else ""

    meta_parts: list[str] = []
    if duration_txt:
        meta_parts.append(f'<span class="lv-inline-meta">{svg_icon("clock", 13)} {duration_txt}</span>')
    if date_txt:
        meta_parts.append(f'<span class="lv-inline-meta">{svg_icon("calendar-days", 13)} {_esc(date_txt)}</span>')
    meta_html = "".join(meta_parts)

    priority_chip = _priority_chip(session.get("priority"))
    is_completed = bool(session.get("completed"))
    raw_status = session.get("status")
    if is_completed:
        status_chip = chip("Completed", "success", dot=False)
    elif raw_status:
        status_chip = chip(_label_for(raw_status), _tone_for(raw_status))
    else:
        status_chip = chip("Scheduled", "outline", dot=False)

    return (
        '<div class="lv-session-item">'
        '<div class="lv-session-date">'
        f'<span class="lv-session-day">{_esc(day_txt)}</span>'
        f'<span class="lv-session-month">{_esc(month_txt)}</span>'
        "</div>"
        '<div class="lv-session-body">'
        f'<div class="lv-session-topic">{topic}</div>'
        f'<div class="lv-session-meta">{meta_html}</div>'
        "</div>"
        f'<div class="lv-session-side">{priority_chip}{status_chip}</div>'
        "</div>"
    )


def study_session_card(session: dict) -> None:
    """Render a single study session row card."""
    st.markdown(study_session_card_html(session), unsafe_allow_html=True)


def study_sessions_list(sessions: list[dict], limit: int | None = None) -> None:
    """Render a list of study session rows in one quiet stack."""
    items = sessions[:limit] if limit else sessions
    if not items:
        return
    body = "".join(study_session_card_html(session) for session in items)
    st.markdown(f'<div class="lv-session-list">{body}</div>', unsafe_allow_html=True)


# ----------------------------------------------------------------------
# Citations
# ----------------------------------------------------------------------
def citation_card(source: dict) -> None:
    """Render a source citation card for AI chat answers."""
    label = source.get("label") or "Source"
    filename = source.get("filename") or "unknown document"
    meta_bits: list[str] = []
    page_number = source.get("page_number")
    if isinstance(page_number, (int, float)) and page_number > 0:
        meta_bits.append(f"page {int(page_number)}")
    location = source.get("source_location")
    if location and "page" not in str(location).lower():
        meta_bits.append(str(location))
    meta_html = (
        f'<div class="lv-citation-meta">{_esc(" · ".join(meta_bits))}</div>'
        if meta_bits
        else ""
    )
    excerpt = source.get("excerpt") or ""
    excerpt_html = (
        f'<div class="lv-citation-excerpt">{_esc(excerpt)}</div>' if excerpt else ""
    )
    st.markdown(
        '<div class="lv-citation">'
        '<div class="lv-citation-head">'
        f'<span class="lv-citation-label">{_esc(label)}</span>'
        f'<span class="lv-citation-file">{_esc(filename)}</span>'
        "</div>"
        f"{meta_html}{excerpt_html}"
        "</div>",
        unsafe_allow_html=True,
    )


# ----------------------------------------------------------------------
# Documents
# ----------------------------------------------------------------------
def _file_type_key(file_type: object) -> str:
    key = str(file_type or "").strip().lower()
    return key if key in ("pdf", "docx", "txt") else "txt"


def _document_size(doc: dict) -> object:
    if doc.get("size_bytes") is not None:
        return doc.get("size_bytes")
    storage_path = doc.get("storage_path")
    if storage_path:
        try:
            return os.path.getsize(storage_path)
        except OSError:
            return None
    return None


def _processing_chip(status: object) -> str:
    key = str(status or "pending").strip().lower()
    if key == "processed":
        return chip("Processed", "success", dot=False, icon="check")
    if key == "failed":
        return chip("Failed", "danger", dot=False, icon="x")
    return chip(_label_for(key), "neutral", dot=False)


def _indexing_chip(status: object) -> str:
    key = str(status or "pending").strip().lower()
    if key == "indexed":
        return chip("Indexed", "success", dot=False, icon="check")
    if key == "failed":
        return chip("Failed", "danger", dot=False, icon="x")
    if key in ("processing", "indexing"):
        return chip("Indexing", "accent", dot=False)
    return chip("Not indexed", "neutral", dot=False)


def document_card_body(doc: dict) -> str:
    """Return the HTML body of a document card (without the outer card)."""
    name = doc.get("original_name") or "Untitled document"
    file_type = str(doc.get("file_type") or "").strip().lower()
    type_key = _file_type_key(file_type)
    type_label = (file_type or "file").upper()
    size_txt = format_file_size(_document_size(doc))
    uploaded = _format_date(doc.get("uploaded_at"), "%d %b %Y", "—")
    char_count = int(_as_float(doc.get("char_count"), 0))
    chunk_count_raw = doc.get("chunk_count")
    if chunk_count_raw is None:
        chunk_count_raw = doc.get("indexed_chunks", 0)
    chunk_count = int(_as_float(chunk_count_raw, 0))
    indexed_chunks = int(_as_float(doc.get("indexed_chunks"), 0))

    processing_status = doc.get("processing_status") or "pending"
    indexing_status = doc.get("indexing_status") or "pending"

    return (
        '<div class="lv-doc-top">'
        f'<span class="lv-doc-icon lv-doc-icon--{type_key}">{svg_icon("documents", 20)}</span>'
        '<div class="lv-doc-main">'
        f'<div class="lv-doc-name">{_esc(name)}</div>'
        '<div class="lv-doc-meta">'
        f'<span class="lv-filetype lv-filetype--{type_key}">{_esc(type_label)}</span>'
        f"<span>{_esc(size_txt)}</span>"
        '<span class="lv-dot">·</span>'
        f"<span>Uploaded {_esc(uploaded)}</span>"
        "</div>"
        "</div>"
        '<div class="lv-doc-status">'
        '<span class="lv-doc-status-pair"><span class="lv-status-key">Processing</span>'
        f"{_processing_chip(processing_status)}</span>"
        '<span class="lv-doc-status-pair"><span class="lv-status-key">Indexing</span>'
        f"{_indexing_chip(indexing_status)}</span>"
        "</div>"
        "</div>"
        '<div class="lv-doc-stats">'
        f"<span><b>{char_count:,}</b> characters</span>"
        f"<span><b>{chunk_count:,}</b> chunks</span>"
        f"<span><b>{indexed_chunks:,}</b> chunks indexed</span>"
        "</div>"
    )


def document_card_content(doc: dict) -> None:
    """Render the HTML content of a document card inside a keyed container."""
    st.markdown(document_card_body(doc), unsafe_allow_html=True)


def document_card(doc: dict) -> None:
    """Render a complete document card (HTML-only convenience wrapper)."""
    st.markdown(
        f'<div class="lv-card">{document_card_body(doc)}</div>',
        unsafe_allow_html=True,
    )


def chunk_card_html(chunk: dict) -> str:
    """Return the HTML for a single document chunk preview."""
    chunk_index = chunk.get("chunk_index")
    label = f"Chunk {chunk_index}" if chunk_index is not None else "Chunk"
    location = chunk.get("source_location")
    if not location and chunk.get("page_number"):
        location = f"Page {chunk.get('page_number')}"
    location_html = (
        f'<span class="lv-chunk-loc">{_esc(location)}</span>' if location else ""
    )
    return (
        '<div class="lv-chunk">'
        '<div class="lv-chunk-head">'
        f'<span class="lv-chunk-index">{_esc(label)}</span>{location_html}'
        "</div>"
        f'<div class="lv-chunk-text">{_esc(chunk.get("content") or "")}</div>'
        "</div>"
    )


# ----------------------------------------------------------------------
# Study plan panels
# ----------------------------------------------------------------------
def _fact(label: str, value: object, icon: str) -> str:
    return (
        '<div class="lv-fact">'
        f'<div class="lv-fact-label">{svg_icon(icon, 13)}<span>{_esc(label)}</span></div>'
        f'<div class="lv-fact-value">{_esc(value)}</div>'
        "</div>"
    )


def _plan_days(plan: dict) -> int | None:
    exam = _parse_date(plan.get("exam_date"))
    if exam is None:
        return None
    return (exam - date.today()).days


def study_plan_panel_html(plan: dict, sessions: list[dict], stats: dict) -> str:
    """Return the HTML for the Dashboard Current Study Plan panel content."""
    exam = _parse_date(plan.get("exam_date"))
    exam_txt = exam.strftime("%d %b %Y") if exam else _format_date(plan.get("exam_date"))
    days = _plan_days(plan)
    if days is None:
        days_txt = "—"
    elif days > 1:
        days_txt = f"{days} days"
    elif days == 1:
        days_txt = "1 day"
    elif days == 0:
        days_txt = "Exam day"
    else:
        days_txt = "Passed"

    daily_hours = _as_float(plan.get("daily_hours"), 0.0)
    daily_txt = f"{daily_hours:g} hrs" if plan.get("daily_hours") is not None else "—"
    total = int(_as_float(stats.get("total_sessions"), len(sessions)))
    completed = int(_as_float(stats.get("completed_sessions"), 0))
    remaining = max(total - completed, 0)
    pct = _as_float(stats.get("completion_percentage"), 0.0)

    facts = "".join(
        [
            _fact("Exam Date", exam_txt, "calendar-days"),
            _fact("Days Remaining", days_txt, "clock"),
            _fact("Daily Study", daily_txt, "book-open"),
            _fact("Total Sessions", total, "layers"),
            _fact("Completed", completed, "check-circle"),
            _fact("Completion", _fmt_pct(pct, "0%"), "target"),
        ]
    )
    progress = (
        '<div class="lv-plan-progress">'
        '<div class="lv-plan-progress-head">'
        '<span class="lv-plan-progress-label">Plan completion</span>'
        f'<span class="lv-plan-progress-pct">{_esc(_fmt_pct(pct, "0%"))}</span>'
        "</div>"
        f"{progress_bar_html(pct, aria_label='Study plan completion')}"
        '<div class="lv-plan-progress-meta">'
        f"<span><b>{completed}</b> of <b>{total}</b> sessions completed</span>"
        f"<span>{remaining} remaining</span>"
        "</div>"
        "</div>"
    )
    return f'<div class="lv-fact-grid lv-fact-grid--compact">{facts}</div>{progress}'


def study_plan_card(plan: dict, sessions: list[dict], stats: dict) -> None:
    """Render the current study plan card (Dashboard-style)."""
    st.markdown(
        f'<div class="lv-card">{study_plan_panel_html(plan, sessions, stats)}</div>',
        unsafe_allow_html=True,
    )


def study_plan_overview(plan: dict, stats: dict, sessions: list[dict]) -> None:
    """Render the study plan overview used on the Study Planner page."""
    exam_txt = _format_date(plan.get("exam_date"))
    days = _plan_days(plan)
    if days is None:
        days_txt = "—"
    elif days > 1:
        days_txt = f"{days} days"
    elif days == 1:
        days_txt = "1 day"
    elif days == 0:
        days_txt = "Exam day"
    else:
        days_txt = f"Passed {abs(days)} days ago"

    total_minutes = sum(
        int(_as_float(session.get("duration_minutes"), 0)) for session in sessions
    )
    hours, minutes = divmod(total_minutes, 60)
    time_txt = f"{hours}h {minutes}m" if hours else f"{minutes}m"
    daily_hours = _as_float(plan.get("daily_hours"), 0.0)
    daily_txt = f"{daily_hours:g} hrs" if plan.get("daily_hours") is not None else "—"
    total = int(_as_float(stats.get("total_sessions"), len(sessions)))
    completed = int(_as_float(stats.get("completed_sessions"), 0))
    pct = _as_float(stats.get("completion_percentage"), 0.0)

    facts = "".join(
        [
            _fact("Exam Date", exam_txt, "calendar-days"),
            _fact("Days Remaining", days_txt, "clock"),
            _fact("Daily Study", daily_txt, "book-open"),
            _fact("Total Study Time", time_txt, "timer"),
            _fact("Completed Sessions", f"{completed} / {total}", "check-circle"),
            _fact("Completion", _fmt_pct(pct, "0%"), "target"),
        ]
    )
    bar = (
        '<div class="lv-plan-progress">'
        '<div class="lv-plan-progress-head">'
        '<span class="lv-plan-progress-label">Plan completion</span>'
        f'<span class="lv-plan-progress-pct">{_esc(_fmt_pct(pct, "0%"))}</span>'
        "</div>"
        f"{progress_bar_html(pct, aria_label='Study plan completion')}"
        "</div>"
    )
    status = str(plan.get("status") or "").strip()
    status_html = chip(_label_for(status), _tone_for(status)) if status else ""
    st.markdown(
        '<div class="lv-card">'
        '<div class="lv-card-head">'
        '<div><div class="lv-card-title">Plan Overview</div>'
        f'<p class="lv-card-sub">Exam on {_esc(exam_txt)} · {_esc(daily_txt)} per day</p></div>'
        f"{status_html}"
        "</div>"
        f'<div class="lv-fact-grid" style="margin-top:14px;">{facts}</div>'
        f'<div style="margin-top:12px;">{bar}</div>'
        "</div>",
        unsafe_allow_html=True,
    )


# ----------------------------------------------------------------------
# Study Planner timetable
# ----------------------------------------------------------------------
def study_session_card_v2(session: dict) -> None:
    """Render a planner timetable session card with a native Complete action."""
    session_id = session.get("id")
    completed = bool(session.get("completed"))
    topic = _esc(session.get("topic") or "Untitled session")
    priority_chip = _priority_chip(session.get("priority")) or chip("Normal priority", "neutral", dot=False)
    status_chip = (
        chip("Completed", "success", dot=False, icon="check")
        if completed
        else chip("Scheduled", "outline", dot=False)
    )

    meta_parts: list[str] = []
    if session.get("scheduled_date"):
        meta_parts.append(
            f'<span class="lv-inline-meta">{svg_icon("calendar-days", 13)} {_esc(_format_date(session.get("scheduled_date")))}</span>'
        )
    if session.get("duration_minutes"):
        meta_parts.append(
            f'<span class="lv-inline-meta">{svg_icon("clock", 13)} {_esc(session.get("duration_minutes"))} min</span>'
        )
    meta_html = "".join(meta_parts)
    description = session.get("description")
    desc_html = (
        f'<div class="lv-planner-session-meta">{_esc(description)}</div>'
        if description
        else ""
    )
    sources = session.get("source_references")
    sources_html = (
        f'<div class="lv-planner-session-foot">Sources: {_esc(sources)}</div>'
        if sources
        else ""
    )
    completed_html = (
        f'<div class="lv-planner-session-foot">Completed {_esc(_format_datetime(session.get("completed_at")))}</div>'
        if completed and session.get("completed_at")
        else ""
    )

    with st.container(key=f"lv_session_card_{session_id}"):
        st.markdown(
            '<div class="lv-planner-session-head">'
            f'<div class="lv-planner-session-topic">{topic}</div>'
            f'<div class="lv-session-side">{priority_chip}{status_chip}</div>'
            "</div>"
            f'<div class="lv-session-meta" style="margin-top:6px;">{meta_html}</div>'
            f"{desc_html}{sources_html}{completed_html}",
            unsafe_allow_html=True,
        )
        if completed:
            st.button(
                "Completed",
                key=f"rowbtn_done_{session_id}",
                icon=MATERIAL["check"],
                type="secondary",
                disabled=True,
                width="stretch",
            )
        else:
            if st.button(
                "Mark complete",
                key=f"rowbtn_complete_{session_id}",
                icon=MATERIAL["check"],
                type="primary",
                width="stretch",
            ):
                PlannerService(db_path=DB_PATH).mark_session_completed(session_id)
                st.rerun()


# ----------------------------------------------------------------------
# Forms (Study Planner & Practice Tests)
# ----------------------------------------------------------------------
def plan_form_card() -> dict | None:
    """Render the study plan creation form. Returns submitted data or None."""
    planner = PlannerService(db_path=DB_PATH)

    with st.container(key="lv_card_plan_form"):
        st.markdown(
            '<div class="lv-card-title">Create a Study Plan</div>'
            '<p class="lv-card-sub">Lab2Viva analyses your uploaded documents, '
            "extracts the key topics, and builds a study schedule leading up to "
            "your exam.</p>",
            unsafe_allow_html=True,
        )
        with st.form("plan_form_v2"):
            col1, col2 = st.columns(2)
            with col1:
                exam_date = st.date_input(
                    "Exam / Viva Date",
                    value=None,
                    min_value=date.today(),
                    help="Select your examination date.",
                )
            with col2:
                daily_hours = st.number_input(
                    "Daily Study Hours",
                    min_value=0.5,
                    max_value=12.0,
                    value=2.0,
                    step=0.5,
                    help="Hours you can study each day (0.5 to 12).",
                )
            generate = st.form_submit_button(
                "Generate study plan",
                type="primary",
                icon=":material/auto_awesome:",
            )

    if generate:
        return {
            "exam_date": exam_date,
            "daily_hours": daily_hours,
            "planner": planner,
        }
    return None


def plan_history_selector(plans: list[dict], current_plan_id: int | None) -> int | None:
    """Render a selector for historical plans. Returns the selected plan ID."""
    if len(plans) <= 1:
        return current_plan_id

    plan_options = {
        plan["id"]: (
            f"Exam {_format_date(plan.get('exam_date'), fallback='—')} "
            f"· created {_format_date(plan.get('created_at'), fallback='—')}"
        )
        for plan in plans
    }
    keys = list(plan_options.keys())
    st.markdown(
        '<div class="lv-card-title" style="margin-top:4px;">Plan History</div>',
        unsafe_allow_html=True,
    )
    selected_plan = st.selectbox(
        "View a previous plan",
        options=keys,
        format_func=lambda plan_id: plan_options[plan_id],
        index=keys.index(current_plan_id) if current_plan_id in keys else 0,
        key="plan_history_select",
    )
    if selected_plan != current_plan_id:
        return selected_plan
    return current_plan_id


def quiz_generation_form(docs: list[dict]) -> dict | None:
    """Render the practice test generation form. Returns submitted data or None."""
    doc_options: dict[int | None, str] = {doc["id"]: doc["original_name"] for doc in docs}
    doc_options[None] = "All uploaded documents"

    with st.container(key="lv_card_quiz_form"):
        st.markdown(
            '<div class="lv-card-title">Generate a Practice Test</div>'
            '<p class="lv-card-sub">Lab2Viva creates multiple-choice questions '
            "from your indexed study material, then grades the test "
            "automatically.</p>",
            unsafe_allow_html=True,
        )
        with st.form("quiz_form_v2"):
            col1, col2 = st.columns([3, 1])
            with col1:
                selected_doc = st.selectbox(
                    "Select Document",
                    options=list(doc_options.keys()),
                    format_func=lambda doc_id: doc_options[doc_id],
                    index=0,
                    help="Choose a specific document or use all documents.",
                )
            with col2:
                num_questions = st.number_input(
                    "Questions",
                    min_value=3,
                    max_value=10,
                    value=5,
                    step=1,
                )
            topic = st.text_input(
                "Topic / Chapter (optional)",
                placeholder="e.g., Chapter 2, Practical 3, Database normalization",
                help="Leave empty for a general test across the selected material.",
            )
            generate = st.form_submit_button(
                "Generate test",
                type="primary",
                icon=":material/quiz:",
            )

    if generate:
        return {
            "document_id": None if selected_doc is None else selected_doc,
            "topic": topic.strip() or None,
            "num_questions": int(num_questions),
        }
    return None


def quiz_question_card(q: dict, answers: dict, key_prefix: str = "q") -> str | None:
    """Render a quiz question card with native radio options (A–D)."""
    qid = q.get("id")
    topic = q.get("topic")
    topic_html = (
        f'<span class="lv-question-topic">{_esc(topic)}</span>' if topic else ""
    )
    with st.container(key=f"lv_quiz_q_{qid}"):
        st.markdown(
            '<div class="lv-question-top">'
            f'<span class="lv-question-label">Question {_esc(qid)}</span>'
            f"{topic_html}"
            "</div>"
            f'<div class="lv-question-text">{_esc(q.get("question_text") or "")}</div>',
            unsafe_allow_html=True,
        )
        selected = st.radio(
            f"Select answer for question {qid}",
            options=["A", "B", "C", "D"],
            format_func=lambda option, q=q: (
                f"{option}.  {q.get('option_' + option.lower(), '')}"
            ),
            key=f"{key_prefix}_{qid}",
            index=None,
            label_visibility="collapsed",
        )
    answers[qid] = selected
    return selected


def quiz_result_summary(result: dict) -> None:
    """Render the quiz result summary with metric cards and a score bar."""
    score = result.get("score_percentage")
    metric_grid(
        [
            {
                "label": "Total Questions",
                "value": str(result.get("total_questions", 0)),
                "help": "Questions in this practice test",
                "icon": "layers",
            },
            {
                "label": "Correct",
                "value": str(result.get("correct_answers", 0)),
                "help": "Answers matching the key",
                "icon": "check-circle",
            },
            {
                "label": "Incorrect",
                "value": str(result.get("incorrect_answers", 0)),
                "help": "Answers to review below",
                "icon": "x",
            },
            {
                "label": "Score",
                "value": _fmt_pct(score),
                "help": "Percentage of correct answers",
                "icon": "target",
            },
        ],
        columns=4,
    )
    st.markdown(
        progress_bar_html(score, aria_label="Quiz score"),
        unsafe_allow_html=True,
    )


def quiz_question_review_card(qr: dict) -> None:
    """Render one question review card after a quiz is submitted."""
    is_correct = bool(qr.get("is_correct"))
    tone = "correct" if is_correct else "incorrect"
    status_html = (
        chip("Correct", "success", dot=False, icon="check")
        if is_correct
        else chip("Incorrect", "danger", dot=False, icon="x")
    )
    qid = qr.get("question_id")
    selected = qr.get("selected_option") or "—"
    correct = qr.get("correct_option") or "—"

    parts = [
        f'<div class="lv-review-card lv-review-card--{tone}">',
        '<div class="lv-review-head">'
        f'<span class="lv-review-number">Question {_esc(qid)}</span>'
        f"{status_html}</div>",
        '<div class="lv-review-answers">'
        f'<span class="lv-review-answer">Your answer: <b>{_esc(selected)}</b></span>'
        f'<span class="lv-review-answer">Correct answer: <b>{_esc(correct)}</b></span>'
        "</div>",
    ]
    if qr.get("explanation"):
        parts.append(
            '<div class="lv-review-explanation">'
            f'<b>Explanation</b> — {_esc(qr.get("explanation"))}</div>'
        )
    if qr.get("source_references"):
        parts.append(
            f'<div class="lv-review-sources">Sources: {_esc(qr.get("source_references"))}</div>'
        )
    parts.append("</div>")
    st.markdown("".join(parts), unsafe_allow_html=True)


# ----------------------------------------------------------------------
# Quiz attempt rows (Dashboard & Practice Tests)
# ----------------------------------------------------------------------
def _review_attempt(attempt_id: object, quiz_id: object, fallback_title: str) -> None:
    """Load a stored attempt and route to the Practice Tests review view."""
    from lab2viva.services.quiz_service import QuizService

    quiz = QuizService(db_path=DB_PATH)
    result = quiz.get_attempt_result(attempt_id)
    if result is None:
        st.error("That quiz attempt could not be loaded.")
        return
    resolved_quiz_id = quiz_id if quiz_id is not None else result.quiz_id
    safe_questions = quiz.get_safe_questions(resolved_quiz_id)
    st.session_state["quiz_submitted"] = True
    st.session_state["quiz_generated"] = True
    st.session_state["quiz_result"] = result.model_dump()
    st.session_state["quiz_id"] = resolved_quiz_id
    st.session_state["safe_questions"] = [q.model_dump() for q in safe_questions]
    st.session_state["_navigate"] = "Practice Tests"
    st.rerun()


def quiz_attempt_card(att: dict) -> None:
    """Render a quiz attempt row with score, correct count, and Review action."""
    attempt_id = att.get("attempt_id")
    if attempt_id is None:
        attempt_id = att.get("id")
    quiz_id = att.get("quiz_id")
    title = att.get("title") or "Practice test"
    score = att.get("score")
    score_value = _as_float(score, 0.0) if score is not None else None
    if score_value is None:
        score_tone = "mid"
    elif score_value >= 70:
        score_tone = "good"
    elif score_value >= 50:
        score_tone = "mid"
    else:
        score_tone = "low"
    score_txt = _fmt_pct(score) if score is not None else "—"

    meta_bits: list[str] = []
    if att.get("topic"):
        meta_bits.append(str(att.get("topic")))
    when = _format_datetime(att.get("attempted_at"))
    if when:
        meta_bits.append(when)
    if attempt_id is not None:
        meta_bits.append(f"Attempt #{attempt_id}")
    meta_html = " · ".join(_esc(bit) for bit in meta_bits)

    correct = att.get("correct_answers")
    total = att.get("total_questions")
    correct_txt = str(correct) if correct is not None else "—"
    total_txt = str(total) if total is not None else "—"

    row_html = (
        '<div class="lv-quiz-row">'
        '<div class="lv-quiz-main">'
        f'<div class="lv-quiz-title">{_esc(title)}</div>'
        f'<div class="lv-quiz-meta">{meta_html}</div>'
        "</div>"
        f'<div class="lv-quiz-score lv-quiz-score--{score_tone}">'
        f'<span class="lv-quiz-score-val">{_esc(score_txt)}</span>'
        '<span class="lv-quiz-score-lbl">score</span>'
        "</div>"
        '<div class="lv-quiz-frac">'
        f'<span class="lv-quiz-frac-val">{_esc(correct_txt)} / {_esc(total_txt)}</span>'
        '<span class="lv-quiz-score-lbl">correct</span>'
        "</div>"
        "</div>"
    )

    with st.container(
        horizontal=True,
        key=f"lv_quiz_row_{attempt_id}",
        vertical_alignment="center",
        gap="small",
    ):
        st.markdown(row_html, unsafe_allow_html=True)
        if st.button(
            "Review",
            key=f"rowbtn_review_{attempt_id}",
            icon=":material/visibility:",
            type="secondary",
            help="Open this attempt in Practice Tests",
        ):
            _review_attempt(attempt_id, quiz_id, title)


# ----------------------------------------------------------------------
# Chat
# ----------------------------------------------------------------------
def chat_message_card(msg: dict, is_user: bool) -> None:
    """Render a single saved chat message as a bubble."""
    role = "user" if is_user else "assistant"
    label = "You" if is_user else "Lab2Viva"
    icon = svg_icon("user", 17) if is_user else svg_icon("sparkles", 17)
    content = _esc(msg.get("content") or "")
    st.markdown(
        f'<div class="lv-msg lv-msg--{role}">'
        f'<span class="lv-msg-avatar">{icon}</span>'
        '<div class="lv-msg-content">'
        f'<span class="lv-msg-label">{label}</span>'
        f'<div class="lv-msg-bubble">{content}</div>'
        "</div>"
        "</div>",
        unsafe_allow_html=True,
    )


def chat_welcome_screen() -> None:
    """Render the empty-conversation welcome area with suggested prompts."""
    st.markdown(
        '<div class="lv-chat-welcome">'
        f'<span class="lv-chat-welcome-icon">{svg_icon("sparkles", 28)}</span>'
        '<div class="lv-chat-welcome-title">Your academic assistant</div>'
        '<p class="lv-chat-welcome-desc">Ask questions about your documents, '
        "build a study schedule, generate practice tests, or check your "
        "preparation progress.</p>"
        "</div>",
        unsafe_allow_html=True,
    )
    st.markdown(
        '<div class="lv-suggest-label">Suggested prompts</div>',
        unsafe_allow_html=True,
    )
    prompts = [
        ("Explain a concept from my uploaded documents", ":material/search:"),
        ("Create a study plan for my upcoming exam", ":material/calendar_month:"),
        ("Generate a practice test", ":material/quiz:"),
        ("Show my academic progress", ":material/monitoring:"),
    ]
    cols = st.columns(2, gap="small")
    for index, (prompt, icon) in enumerate(prompts):
        with cols[index % 2]:
            if st.button(
                prompt,
                key=f"suggest_{index}",
                icon=icon,
                type="secondary",
                width="stretch",
            ):
                st.session_state["_suggested_prompt"] = prompt
                st.rerun()


def agent_activity_card(entry: dict) -> None:
    """Render one agent tool-activity entry."""
    ok = str(entry.get("status", "")).lower() == "success"
    tone_cls = "" if ok else " lv-activity--error"
    icon = svg_icon("check", 15) if ok else svg_icon("alert", 15)
    status_html = chip("Success", "success", dot=False) if ok else chip(
        _label_for(entry.get("status") or "error"), "danger", dot=False
    )
    error_html = (
        f'<div class="lv-activity-error">{_esc(entry.get("error"))}</div>'
        if entry.get("error")
        else ""
    )
    st.markdown(
        f'<div class="lv-activity{tone_cls}">'
        f'<span class="lv-activity-icon">{icon}</span>'
        '<div class="lv-activity-body">'
        '<div class="lv-activity-head">'
        f'<span class="lv-activity-tool">{_esc(entry.get("tool") or "Tool")}</span>'
        f"{status_html}</div>"
        f'<div class="lv-activity-summary">{_esc(entry.get("summary") or "")}</div>'
        f"{error_html}"
        "</div>"
        "</div>",
        unsafe_allow_html=True,
    )


# ----------------------------------------------------------------------
# Progress page
# ----------------------------------------------------------------------
def progress_overview_card(summary: dict) -> None:
    """Render the progress overview metrics as a responsive grid."""
    session_stats = summary.get("session_stats", {}) or {}
    quiz_stats = summary.get("quiz_stats", {}) or {}
    average = quiz_stats.get("average_score")
    metric_grid(
        [
            {
                "label": "Study Sessions",
                "value": str(session_stats.get("total_sessions", 0)),
                "help": "Scheduled across all plans",
                "icon": "layers",
            },
            {
                "label": "Completed Sessions",
                "value": str(session_stats.get("completed_sessions", 0)),
                "help": "Marked as complete",
                "icon": "check-circle",
            },
            {
                "label": "Completion",
                "value": _fmt_pct(session_stats.get("completion_percentage", 0)),
                "help": "Share of scheduled sessions done",
                "icon": "target",
            },
            {
                "label": "Quiz Attempts",
                "value": str(quiz_stats.get("attempt_count", 0)),
                "help": "Graded practice test attempts",
                "icon": "quiz",
            },
            {
                "label": "Average Score",
                "value": _fmt_pct(average) if average is not None else "—",
                "help": "Mean quiz percentage",
                "icon": "chart",
            },
        ],
        columns=5,
    )


def quiz_performance_card(quiz_stats: dict) -> None:
    """Render the quiz performance summary metrics."""
    average = quiz_stats.get("average_score")
    best = quiz_stats.get("best_score")
    metric_grid(
        [
            {
                "label": "Total Attempts",
                "value": str(quiz_stats.get("attempt_count", 0)),
                "help": "Saved quiz attempts",
                "icon": "layers",
            },
            {
                "label": "Average Score",
                "value": _fmt_pct(average) if average is not None else "—",
                "help": "Across all attempts",
                "icon": "target",
            },
            {
                "label": "Best Score",
                "value": _fmt_pct(best) if best is not None else "—",
                "help": "Highest attempt score",
                "icon": "trophy",
            },
        ],
        columns=3,
    )


def topic_performance_card(topic: dict) -> None:
    """Render one topic-wise performance row."""
    name = topic.get("topic") or "General"
    pct = _as_float(topic.get("score_percentage"), 0.0)
    correct = int(_as_float(topic.get("correct_count"), 0))
    total = int(_as_float(topic.get("question_count"), 0))
    status = "Weak" if pct < 50 else "OK"
    tone = "danger" if pct < 50 else "success"
    st.markdown(
        '<div class="lv-topic-row">'
        '<div class="lv-topic-main">'
        f'<div class="lv-topic-name">{_esc(name)}</div>'
        f'<div class="lv-topic-meta">{correct} of {total} questions correct</div>'
        '<div style="margin-top:8px;max-width:360px;">'
        f'{progress_bar_html(pct, aria_label=f"{name} accuracy")}</div>'
        "</div>"
        '<div class="lv-topic-side">'
        f'<span class="lv-topic-score">{_esc(_fmt_pct(pct))}</span>'
        f"{chip(status, tone, dot=False)}"
        "</div>"
        "</div>",
        unsafe_allow_html=True,
    )


def weak_topic_card(topic: dict) -> None:
    """Render one weak-topic card."""
    name = topic.get("topic") or "General"
    pct = _as_float(topic.get("score_percentage"), 0.0)
    correct = int(_as_float(topic.get("correct_count"), 0))
    total = int(_as_float(topic.get("question_count"), 0))
    st.markdown(
        '<div class="lv-weak-card">'
        '<div class="lv-weak-head">'
        f'<span class="lv-weak-title">{_esc(name)}</span>'
        f'{chip(f"{_fmt_pct(pct)} accuracy", "danger", dot=False)}</div>'
        f'<div class="lv-weak-meta">{correct} of {total} answered questions '
        "correct — topics need at least two answered questions with accuracy "
        "below 50%.</div>"
        "</div>",
        unsafe_allow_html=True,
    )


def quiz_score_history_section(attempts: list[dict]) -> None:
    """Render the quiz score history line chart."""
    if not attempts:
        empty_state(
            "No quiz attempts recorded.",
            "Take a practice test in the Practice Tests section to see your "
            "score history.",
            icon="chart",
        )
        return

    count = len(attempts)
    width, height = 680.0, 240.0
    left, right, top, bottom = 48.0, 22.0, 24.0, 38.0
    plot_w = width - left - right
    plot_h = height - top - bottom
    baseline_y = top + plot_h

    points: list[tuple[float, float, float]] = []
    for idx, attempt in enumerate(attempts):
        score = max(0.0, min(100.0, _as_float(attempt.get("score"), 0.0)))
        x = left + plot_w / 2 if count == 1 else left + plot_w * idx / (count - 1)
        y = top + plot_h * (1 - score / 100.0)
        points.append((x, y, score))

    line_d = " ".join(
        f"{'M' if i == 0 else 'L'}{x:.1f} {y:.1f}"
        for i, (x, y, _score) in enumerate(points)
    )
    area_d = (
        f"M{points[0][0]:.1f} {baseline_y:.1f} "
        + " ".join(f"L{x:.1f} {y:.1f}" for x, y, _score in points)
        + f" L{points[-1][0]:.1f} {baseline_y:.1f} Z"
    )

    grid_svg: list[str] = []
    for tick in (0, 25, 50, 75, 100):
        ty = top + plot_h * (1 - tick / 100)
        grid_svg.append(
            f'<line class="lv-chart-grid" x1="{left:.1f}" y1="{ty:.1f}" '
            f'x2="{width - right:.1f}" y2="{ty:.1f}"/>'
        )
        grid_svg.append(
            f'<text class="lv-chart-axis-label" x="{left - 10:.1f}" '
            f'y="{ty + 4:.1f}" text-anchor="end">{tick}%</text>'
        )

    if count <= 7:
        label_indices = list(range(count))
    else:
        label_count = 6
        label_indices = sorted(
            {round(i * (count - 1) / (label_count - 1)) for i in range(label_count)}
        )

    dots_svg: list[str] = []
    xlabels_svg: list[str] = []
    for idx, (x, y, score) in enumerate(points):
        parsed = _parse_date(attempts[idx].get("attempted_at"))
        raw_date = str(attempts[idx].get("attempted_at") or "")
        when_label = parsed.strftime("%d %b %Y") if parsed else raw_date[:10]
        short_label = parsed.strftime("%d %b") if parsed else raw_date[:10]
        is_latest = idx == count - 1
        dot_cls = "lv-chart-dot lv-chart-dot--latest" if is_latest else "lv-chart-dot"
        radius = 5.0 if is_latest else 4.2
        dots_svg.append(
            f'<circle class="{dot_cls}" cx="{x:.1f}" cy="{y:.1f}" r="{radius}">'
            f"<title>{_esc(when_label)} — {_esc(_fmt_pct(score))}</title></circle>"
        )
        if count <= 9 or is_latest:
            dots_svg.append(
                f'<text class="lv-chart-value" x="{x:.1f}" y="{y - 11:.1f}" '
                f'text-anchor="middle">{_esc(_fmt_pct(score))}</text>'
            )
        if idx in label_indices:
            xlabels_svg.append(
                f'<text class="lv-chart-x-label" x="{x:.1f}" y="{height - 12:.1f}" '
                f'text-anchor="middle">{_esc(short_label)}</text>'
            )

    chart_html = (
        '<div class="lv-chart-card">'
        '<div class="lv-chart-head">'
        "<div>"
        '<div class="lv-chart-title">Score Over Time</div>'
        '<div class="lv-chart-sub">Every graded quiz attempt, oldest to newest</div>'
        "</div>"
        '<div class="lv-chart-legend">'
        '<span class="lv-chart-swatch"></span>Score (%)'
        "</div>"
        "</div>"
        '<div class="lv-chart-scroll">'
        f'<svg class="lv-chart-svg" viewBox="0 0 {int(width)} {int(height)}" '
        'role="img" '
        f'aria-label="Quiz score history line chart across {count} attempts">'
        "<defs>"
        '<linearGradient id="lvScoreFill" x1="0" y1="0" x2="0" y2="1">'
        '<stop offset="0%" stop-color="#963F50" stop-opacity="0.20"/>'
        '<stop offset="100%" stop-color="#963F50" stop-opacity="0.02"/>'
        "</linearGradient>"
        "</defs>"
        f'{"".join(grid_svg)}'
        f'<path class="lv-chart-area" d="{area_d}"/>'
        f'<path class="lv-chart-line" d="{line_d}"/>'
        f'{"".join(dots_svg)}'
        f'{"".join(xlabels_svg)}'
        "</svg>"
        "</div>"
        "</div>"
    )
    st.markdown(chart_html, unsafe_allow_html=True)


def recent_activity_card(activities: list[dict]) -> None:
    """Render recent completed-session activity rows."""
    if not activities:
        empty_state(
            "No recent activity.",
            "Complete study sessions to see your activity here.",
            icon="check-circle",
        )
        return

    rows: list[str] = []
    for activity in activities[:10]:
        title = activity.get("title") or activity.get("topic") or "Activity"
        timestamp = activity.get("timestamp") or activity.get("attempted_at") or ""
        when = _format_datetime(timestamp) if timestamp else ""
        meta_html = (
            f'<div class="lv-activity-row-meta">{_esc(when)}</div>' if when else ""
        )
        score_html = ""
        score = activity.get("score")
        if score is not None:
            value = _as_float(score, 0.0)
            tone = "good" if value >= 70 else "mid" if value >= 50 else "low"
            score_html = (
                f'<span class="lv-activity-row-score lv-activity-row-score--{tone}">'
                f"{_esc(_fmt_pct(score))}</span>"
            )
        rows.append(
            '<div class="lv-activity-row">'
            '<div class="lv-activity-row-main">'
            f'<div class="lv-activity-row-title">{_esc(title)}</div>'
            f"{meta_html}</div>"
            f"{score_html}</div>"
        )
    st.markdown("".join(rows), unsafe_allow_html=True)
