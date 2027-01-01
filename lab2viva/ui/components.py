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


def _plural(count: int, word: str, plural: str | None = None) -> str:
    return f"{count} {word if count == 1 else (plural or word + 's')}"


def _format_minutes(total_minutes: object) -> str:
    try:
        minutes = max(0, int(_as_float(total_minutes, 0.0)))
    except (TypeError, ValueError):
        minutes = 0
    hours, mins = divmod(minutes, 60)
    if hours and mins:
        return f"{hours}h {mins}m"
    if hours:
        return f"{hours}h"
    return f"{mins}m"


def _day_title(value: object) -> str:
    """Format a YYYY-MM-DD study day as e.g. 'Thu, 31 Dec 2026'."""
    parsed = _parse_date(value)
    if parsed is not None:
        return parsed.strftime("%a, %d %b %Y")
    return str(value) if value else "Unscheduled"


# ----------------------------------------------------------------------
# Inline notices (compact, non-warning replacements for setup messages)
# ----------------------------------------------------------------------
_NOTICE_TONES = ("info", "success", "warning", "danger")


def notice_html(kind: str, title: str, message: str = "") -> str:
    """Return a compact inline notice (icon tile + title + supporting line)."""
    tone = kind if kind in _NOTICE_TONES else "info"
    icon = {
        "success": "check-circle",
        "danger": "alert",
        "warning": "info",
    }.get(tone, "info")
    message_html = (
        f'<div class="lv-notice-text">{_esc(message)}</div>' if message else ""
    )
    return (
        f'<div class="lv-notice lv-notice--{tone}" role="status">'
        f'<span class="lv-notice-icon">{svg_icon(icon, 16)}</span>'
        '<div class="lv-notice-body">'
        f'<div class="lv-notice-title">{_esc(title)}</div>'
        f"{message_html}</div></div>"
    )


def notice(kind: str, title: str, message: str = "") -> None:
    """Render a compact inline notice."""
    st.markdown(notice_html(kind, title, message), unsafe_allow_html=True)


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
_PRIORITY_TONES: dict[str, str] = {
    "high": "accent",     # burgundy
    "medium": "warning",  # muted amber
    "low": "low",         # muted neutral-green
}


def _priority_chip(priority: object) -> str:
    if not priority:
        return ""
    key = str(priority).strip().lower()
    tone = _PRIORITY_TONES.get(key, _tone_for(key))
    return chip(f"{_label_for(key)} priority", tone, dot=False)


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
def _chunk_label(value: object) -> str | None:
    """Return a ``Chunk N`` label only for a real, non-negative chunk index."""
    if value is None or isinstance(value, bool):
        return None
    text = str(value).strip()
    if not text:
        return None
    try:
        number = int(float(text))
    except ValueError:
        return None
    if number < 0:
        return None
    return f"Chunk {number}"


def citation_card_html(source: dict) -> str:
    """Return the HTML for one retrieved-source reference.

    Only metadata supplied by the retrieval layer is rendered (never invented):
    citation label, filename, page, location, chunk index, and the quoted
    excerpt from the matched chunk.
    """
    label = source.get("label") or "Source"
    filename = source.get("filename") or "unknown document"
    meta_bits: list[str] = []
    page_number = source.get("page_number")
    if isinstance(page_number, (int, float)) and page_number > 0:
        meta_bits.append(f"Page {int(page_number)}")
    location = source.get("source_location")
    location_text = str(location).strip() if location is not None else ""
    if location_text and "page" not in location_text.lower():
        meta_bits.append(location_text)
    chunk_text = _chunk_label(source.get("chunk_index"))
    if chunk_text:
        meta_bits.append(chunk_text)
    meta_items = "".join(
        f'<span class="lv-citation-meta-item">{_esc(bit)}</span>' for bit in meta_bits
    )
    meta_html = (
        f'<div class="lv-citation-meta">{meta_items}</div>' if meta_items else ""
    )
    excerpt = source.get("excerpt") or ""
    excerpt_html = (
        '<div class="lv-citation-quote">'
        f'<div class="lv-citation-excerpt">{_esc(excerpt)}</div>'
        "</div>"
        if excerpt
        else ""
    )
    return (
        '<div class="lv-citation">'
        '<div class="lv-citation-head">'
        '<span class="lv-citation-icon">'
        f"{svg_icon('documents', 15)}</span>"
        f'<span class="lv-citation-label">{_esc(label)}</span>'
        f'<span class="lv-citation-file">{_esc(filename)}</span>'
        "</div>"
        f"{meta_html}{excerpt_html}"
        "</div>"
    )


def citation_card(source: dict) -> None:
    """Render a source citation card for AI chat answers."""
    st.markdown(citation_card_html(source), unsafe_allow_html=True)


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


def _countdown_info(plan: dict) -> dict:
    """Return truthful countdown copy for a plan's exam date."""
    exam = _parse_date(plan.get("exam_date"))
    if exam is None:
        return {"value": "—", "label": "exam date not set", "state": "neutral", "days": None}
    days = (exam - date.today()).days
    if days > 1:
        return {"value": str(days), "label": "days until exam", "state": "upcoming", "days": days}
    if days == 1:
        return {"value": "1", "label": "day until exam", "state": "soon", "days": days}
    if days == 0:
        return {"value": "Today", "label": "exam day", "state": "today", "days": days}
    return {
        "value": str(abs(days)),
        "label": f"{'day' if abs(days) == 1 else 'days'} since exam",
        "state": "past",
        "days": days,
    }


def study_plan_overview(
    plan: dict,
    stats: dict,
    sessions: list[dict],
    *,
    is_historical: bool = False,
) -> None:
    """Render the Study Planner plan overview with an exam countdown hero."""
    exam = _parse_date(plan.get("exam_date"))
    exam_txt = exam.strftime("%d %b %Y") if exam else _format_date(plan.get("exam_date"))
    weekday_txt = exam.strftime("%A") if exam else ""
    countdown = _countdown_info(plan)
    total = int(_as_float(stats.get("total_sessions"), len(sessions)))
    completed = int(_as_float(stats.get("completed_sessions"), 0))
    remaining = max(total - completed, 0)
    pct = _as_float(stats.get("completion_percentage"), 0.0)
    total_minutes = sum(
        int(_as_float(session.get("duration_minutes"), 0)) for session in sessions
    )
    time_txt = _format_minutes(total_minutes)
    daily_hours = _as_float(plan.get("daily_hours"), 0.0)
    daily_txt = f"{daily_hours:g} hrs" if plan.get("daily_hours") is not None else "—"
    created_txt = _format_date(plan.get("created_at"))

    all_done = total > 0 and completed >= total
    raw_status = str(plan.get("status") or "").strip().lower()
    if all_done:
        status_html = chip("Completed", "success", dot=False, icon="check")
    elif raw_status:
        status_html = chip(_label_for(raw_status), _tone_for(raw_status))
    else:
        status_html = chip("Active", "success")
    history_html = (
        chip("Earlier plan", "outline", dot=False, icon="history")
        if is_historical
        else ""
    )

    exam_line = (
        f'<span class="lv-plan-hero-weekday">{_esc(weekday_txt)}</span>'
        if weekday_txt
        else ""
    )
    facts = "".join(
        [
            _fact("Total sessions", total, "layers"),
            _fact("Completed", completed, "check-circle"),
            _fact("Remaining", remaining, "clock"),
            _fact("Scheduled time", time_txt, "timer"),
        ]
    )
    body = (
        '<div class="lv-plan-overview-head">'
        "<div>"
        '<div class="lv-card-title">Plan overview</div>'
        f'<p class="lv-plan-overview-sub">Exam on {_esc(exam_txt)} · created {_esc(created_txt)}</p>'
        "</div>"
        f'<div class="lv-plan-overview-chips">{status_html}{history_html}</div>'
        "</div>"
        f'<div class="lv-plan-hero lv-plan-hero--{countdown["state"]}">'
        '<div class="lv-plan-countdown">'
        f'<div class="lv-plan-countdown-value">{_esc(countdown["value"])}</div>'
        f'<div class="lv-plan-countdown-label">{_esc(countdown["label"])}</div>'
        "</div>"
        '<div class="lv-plan-hero-main">'
        '<div class="lv-plan-hero-kicker">Exam countdown</div>'
        f'<div class="lv-plan-hero-exam">{exam_line}<span>{_esc(exam_txt)}</span></div>'
        '<div class="lv-plan-hero-meta">'
        f'<span>{svg_icon("book-open", 13)} {_esc(daily_txt)} daily study</span>'
        f'<span>{svg_icon("layers", 13)} {_esc(_plural(total, "session"))}</span>'
        "</div>"
        "</div>"
        "</div>"
        f'<div class="lv-plan-facts">{facts}</div>'
        '<div class="lv-plan-progress lv-plan-progress--overview">'
        '<div class="lv-plan-progress-head">'
        '<span class="lv-plan-progress-label">Plan completion</span>'
        f'<span class="lv-plan-progress-pct">{_esc(_fmt_pct(pct, "0%"))}</span>'
        "</div>"
        f"{progress_bar_html(pct, aria_label='Study plan completion')}"
        '<div class="lv-plan-progress-meta">'
        f"<span><b>{completed}</b> of <b>{total}</b> sessions completed</span>"
        f"<span>{remaining} remaining · {_esc(time_txt)} scheduled</span>"
        "</div>"
        "</div>"
    )
    with st.container(key="lv_card_plan_overview"):
        st.markdown(body, unsafe_allow_html=True)


def planner_empty_overview() -> None:
    """Render the compact no-plan panel used beside the creation form."""
    with st.container(key="lv_card_plan_empty"):
        st.markdown(
            '<div class="lv-plan-empty">'
            f'<span class="lv-plan-empty-icon">{svg_icon("calendar-days", 24)}</span>'
            '<div class="lv-plan-empty-title">No study plan yet</div>'
            '<p class="lv-plan-empty-text">Create your first plan to see your exam '
            "countdown, preparation progress, and a day-by-day timetable here.</p>"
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
    priority_raw = str(session.get("priority") or "").strip().lower()
    priority_key = priority_raw if priority_raw in ("high", "medium", "low") else "normal"
    priority_chip = _priority_chip(session.get("priority")) or chip(
        "Normal priority", "neutral", dot=False
    )
    status_chip = (
        chip("Completed", "success", dot=False, icon="check")
        if completed
        else chip("Scheduled", "outline", dot=False)
    )

    meta_parts: list[str] = []
    if session.get("scheduled_date"):
        meta_parts.append(
            f'<span class="lv-inline-meta">{svg_icon("calendar-days", 13)} '
            f'{_esc(_format_date(session.get("scheduled_date"), "%a, %d %b %Y"))}</span>'
        )
    if session.get("duration_minutes") not in (None, ""):
        meta_parts.append(
            f'<span class="lv-inline-meta">{svg_icon("clock", 13)} '
            f'{_esc(int(_as_float(session.get("duration_minutes"), 0)))} min</span>'
        )
    meta_html = "".join(meta_parts)
    description = session.get("description")
    desc_html = (
        f'<p class="lv-planner-session-desc">{_esc(description)}</p>'
        if description
        else ""
    )
    sources = session.get("source_references")
    sources_html = (
        '<div class="lv-planner-session-foot">'
        f'{svg_icon("documents", 13)}<span><b>Sources</b> {_esc(sources)}</span></div>'
        if sources
        else ""
    )
    completed_at = session.get("completed_at")
    completed_html = (
        '<div class="lv-planner-session-done">'
        f'{svg_icon("check-circle", 13)}<span>Completed {_esc(_format_datetime(completed_at))}</span></div>'
        if completed and completed_at
        else ""
    )
    done_cls = " lv-planner-session--done" if completed else ""

    with st.container(key=f"lv_session_card_{session_id}"):
        st.markdown(
            f'<div class="lv-planner-session lv-planner-session--{priority_key}{done_cls}">'
            '<div class="lv-planner-session-head">'
            f'<div class="lv-planner-session-topic">{topic}</div>'
            f'<div class="lv-session-side">{priority_chip}{status_chip}</div>'
            "</div>"
            f'<div class="lv-session-meta lv-planner-session-meta-row">{meta_html}</div>'
            f"{desc_html}{sources_html}{completed_html}"
            "</div>",
            unsafe_allow_html=True,
        )
        if completed:
            st.button(
                "Completed",
                key=f"rowbtn_done_{session_id}",
                icon=MATERIAL["check"],
                type="secondary",
                disabled=True,
                width="content",
            )
        else:
            if st.button(
                "Mark complete",
                key=f"rowbtn_complete_{session_id}",
                icon=MATERIAL["check"],
                type="primary",
                width="content",
            ):
                PlannerService(db_path=DB_PATH).mark_session_completed(session_id)
                st.rerun()


def study_timetable(sessions: list[dict]) -> None:
    """Render the chronological, date-grouped study timetable."""
    by_date: dict[str, list[dict]] = {}
    for session in sessions:
        day = str(session.get("scheduled_date") or "")
        by_date.setdefault(day, []).append(session)
    days = sorted(by_date.keys())
    if not days:
        return
    default_open = next(
        (
            day
            for day in days
            if any(not session.get("completed") for session in by_date[day])
        ),
        days[0],
    )
    with st.container(key="lv_timetable"):
        for day in days:
            day_sessions = by_date[day]
            day_count = len(day_sessions)
            day_total = sum(
                int(_as_float(session.get("duration_minutes"), 0))
                for session in day_sessions
            )
            day_done = sum(1 for session in day_sessions if session.get("completed"))
            done_txt = (
                "all done" if day_done == day_count else f"{day_done}/{day_count} done"
            )
            label = (
                f"{_day_title(day)}  ·  {_plural(day_count, 'session')}  ·  "
                f"{_format_minutes(day_total)}  ·  {done_txt}"
            )
            with st.expander(label, expanded=(day == default_open)):
                for session in day_sessions:
                    study_session_card_v2(session)


# ----------------------------------------------------------------------
# Forms (Study Planner & Practice Tests)
# ----------------------------------------------------------------------
def plan_form_card() -> dict | None:
    """Render the study plan creation form. Returns submitted data or None."""
    planner = PlannerService(db_path=DB_PATH)

    with st.container(key="lv_card_plan_form"):
        st.markdown(
            '<div class="lv-form-eyebrow">New plan</div>'
            '<div class="lv-card-title">Create a Study Plan</div>'
            '<p class="lv-card-sub">Lab2Viva analyses your uploaded documents, '
            "extracts the key topics, and builds a day-by-day schedule leading up "
            "to your exam.</p>",
            unsafe_allow_html=True,
        )
        with st.form("plan_form_v2"):
            col1, col2 = st.columns(2)
            with col1:
                exam_date = st.date_input(
                    "Exam / Viva Date",
                    value=None,
                    min_value=date.today(),
                    help="Choose the date of your exam or viva. Sessions run from today until the day before.",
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
                "Generate Study Plan",
                type="primary",
                icon=":material/auto_awesome:",
                width="stretch",
            )

    if generate:
        return {
            "exam_date": exam_date,
            "daily_hours": daily_hours,
            "planner": planner,
        }
    return None


def _plan_history_meta(planner: PlannerService, plan: dict) -> dict:
    """Collect display metadata for one saved plan (read-only)."""
    stats = planner.get_completion_stats(plan["id"])
    total = int(_as_float(stats.get("total_sessions"), 0))
    completed = int(_as_float(stats.get("completed_sessions"), 0))
    raw_status = str(plan.get("status") or "active").strip().lower()
    if total > 0 and completed >= total:
        status_label, tone = "Completed", "success"
    else:
        status_label, tone = _label_for(raw_status), _tone_for(raw_status)
    return {
        "exam": _format_date(plan.get("exam_date"), fallback="—"),
        "created": _format_date(plan.get("created_at"), fallback="—"),
        "status_label": status_label,
        "tone": tone,
        "total": total,
        "completed": completed,
    }


def plan_history_selector(plans: list[dict], current_plan_id: int | None) -> int | None:
    """Render the plan-history strip. Returns the plan ID that should be viewed.

    Selecting an earlier plan only changes which saved plan is displayed — it
    never edits or deletes the newest plan.
    """
    if not plans:
        return current_plan_id

    planner = PlannerService(db_path=DB_PATH)
    keys = [plan["id"] for plan in plans]
    latest_id = keys[0]
    target = current_plan_id if current_plan_id in keys else latest_id

    if len(plans) == 1:
        with st.container(key="lv_plan_history_panel"):
            st.markdown(
                '<div class="lv-history-head">'
                f'<span class="lv-history-icon">{svg_icon("history", 16)}</span>'
                '<div class="lv-history-head-text">'
                '<div class="lv-history-title">Plan history</div>'
                '<p class="lv-history-sub">No earlier plans yet. When you generate a '
                "new plan, this one stays available here.</p>"
                "</div></div>",
                unsafe_allow_html=True,
            )
        return target

    meta = {plan["id"]: _plan_history_meta(planner, plan) for plan in plans}

    def _option_label(plan_id: int) -> str:
        info = meta[plan_id]
        prefix = "Newest · " if plan_id == latest_id else ""
        return (
            f"{prefix}Exam {info['exam']} · Created {info['created']} · "
            f"{info['status_label']} · {_plural(info['total'], 'session')}"
        )

    # Keep the selectbox in sync with programmatic plan changes (new plan
    # created, "View latest plan" clicked) without discarding user changes.
    synced_target = st.session_state.get("_plan_history_synced")
    if synced_target != target:
        st.session_state["plan_history_select"] = target
        st.session_state["_plan_history_synced"] = target
    elif st.session_state.get("plan_history_select") not in keys:
        st.session_state["plan_history_select"] = target

    with st.container(key="lv_plan_history_panel"):
        st.markdown(
            '<div class="lv-history-head">'
            f'<span class="lv-history-icon">{svg_icon("history", 16)}</span>'
            '<div class="lv-history-head-text">'
            '<div class="lv-history-title">Plan history</div>'
            f'<p class="lv-history-sub">{len(plans)} saved plans · newest first. '
            "Select an earlier plan to review it; your newest plan is never "
            "changed or deleted.</p>"
            "</div></div>",
            unsafe_allow_html=True,
        )
        selected = st.selectbox(
            "View a previous plan",
            options=keys,
            format_func=_option_label,
            key="plan_history_select",
        )
        chosen = selected if selected in keys else target
        info = meta[chosen]
        st.markdown(
            '<div class="lv-history-meta">'
            '<span class="lv-history-fact"><span class="lv-history-key">Exam date</span>'
            f'<span class="lv-history-val">{_esc(info["exam"])}</span></span>'
            '<span class="lv-history-fact"><span class="lv-history-key">Created</span>'
            f'<span class="lv-history-val">{_esc(info["created"])}</span></span>'
            '<span class="lv-history-fact"><span class="lv-history-key">Status</span>'
            f'<span class="lv-history-val">{chip(info["status_label"], info["tone"], dot=False)}</span></span>'
            '<span class="lv-history-fact"><span class="lv-history-key">Sessions</span>'
            f'<span class="lv-history-val">{_esc(_plural(info["total"], "session"))} · '
            f'{info["completed"]} completed</span></span>'
            "</div>",
            unsafe_allow_html=True,
        )
        if chosen != latest_id:
            with st.container(
                horizontal=True,
                key="lv_history_older_bar",
                vertical_alignment="center",
            ):
                st.markdown(
                    '<div class="lv-history-viewing">'
                    f'{svg_icon("eye", 14)}<span>Viewing an earlier plan. Your latest plan is unchanged.</span>'
                    "</div>",
                    unsafe_allow_html=True,
                )
                if st.button(
                    "View latest plan",
                    key="plan_view_latest",
                    icon=MATERIAL["arrow_forward"],
                    type="secondary",
                ):
                    return latest_id
        return chosen


def quiz_generation_form(docs: list[dict]) -> dict | None:
    """Render the practice test generation form. Returns submitted data or None."""
    doc_options: dict[int | None, str] = {None: "All uploaded documents"}
    for doc in docs:
        doc_options[doc["id"]] = doc["original_name"]

    with st.container(key="lv_card_quiz_form"):
        st.markdown(
            '<div class="lv-quiz-form-head">'
            f'<span class="lv-quiz-form-icon">{svg_icon("quiz", 20)}</span>'
            "<div>"
            '<div class="lv-card-title">Generate a Practice Test</div>'
            '<p class="lv-card-sub">Choose a document or use all of your material, '
            "set the number of questions, and optionally focus on one topic. "
            "Lab2Viva writes multiple-choice questions and grades the test "
            "automatically.</p>"
            "</div></div>",
            unsafe_allow_html=True,
        )
        with st.form("quiz_form_v2"):
            col1, col2 = st.columns(
                [3, 1], gap="medium", vertical_alignment="bottom"
            )
            with col1:
                selected_doc = st.selectbox(
                    "Select document",
                    options=list(doc_options.keys()),
                    format_func=lambda doc_id: doc_options[doc_id],
                    index=0,
                    help="Choose one specific document or use all uploaded documents.",
                )
            with col2:
                num_questions = st.number_input(
                    "Number of questions",
                    min_value=3,
                    max_value=10,
                    value=5,
                    step=1,
                    help="Choose between 3 and 10 questions.",
                )
            topic = st.text_input(
                "Topic or chapter (optional)",
                placeholder="e.g., Chapter 2, Practical 3, Database normalization",
                help="Leave empty for a general test across the selected material.",
            )
            generate = st.form_submit_button(
                "Generate Test",
                type="primary",
                icon=":material/quiz:",
                width="stretch",
            )

    if generate:
        return {
            "document_id": None if selected_doc is None else selected_doc,
            "topic": topic.strip() or None,
            "num_questions": int(num_questions),
        }
    return None


def quiz_workspace_header(
    quiz_record: dict,
    questions: list[dict],
    answers: dict,
    attempt_id: object = None,
) -> None:
    """Render the exam workspace header: title, meta, and truthful progress."""
    total = len(questions)
    question_ids = [q.get("id") for q in questions]
    answered_flags = [
        str(answers.get(qid) or "") in {"A", "B", "C", "D"} for qid in question_ids
    ]
    answered = sum(1 for flag in answered_flags if flag)
    pct = (answered / total * 100.0) if total else 0.0
    topic = str(quiz_record.get("topic") or "General").strip() or "General"
    title = quiz_record.get("title") or "Practice test"

    index_items = "".join(
        f'<span class="lv-quiz-index-item{" is-answered" if flag else ""}" '
        f'role="listitem" aria-label="Question {number}: '
        f'{"answered" if flag else "not answered"}">{number}</span>'
        for number, flag in enumerate(answered_flags, start=1)
    )
    st.markdown(
        '<div class="lv-quiz-workspace">'
        '<div class="lv-quiz-workspace-main">'
        '<div class="lv-quiz-workspace-kicker">Practice test in progress</div>'
        f'<div class="lv-quiz-workspace-title">{_esc(title)}</div>'
        '<div class="lv-quiz-workspace-meta">'
        f'{chip(topic, "accent", dot=False)}'
        f"<span>Total questions: <b>{total}</b></span>"
        f"<span>Attempt #{_esc(attempt_id if attempt_id is not None else '—')}</span>"
        "</div></div>"
        '<div class="lv-quiz-workspace-progress">'
        '<div class="lv-quiz-progress-head"><span>Answered</span>'
        f"<b>{answered} of {total}</b></div>"
        f'{progress_bar_html(pct, aria_label="Questions answered")}'
        f'<div class="lv-quiz-index" role="list" aria-label="Question progress">'
        f"{index_items}</div>"
        "</div></div>",
        unsafe_allow_html=True,
    )


def quiz_question_card(
    q: dict,
    answers: dict,
    key_prefix: str = "q",
    *,
    number: int | None = None,
    total: int | None = None,
) -> str | None:
    """Render a quiz question card with native radio options (A–D)."""
    qid = q.get("id")
    if number is not None and total is not None:
        label = f"Question {number} of {total}"
    else:
        label = f"Question {number if number is not None else qid}"
    topic = q.get("topic")
    topic_html = chip(topic, "neutral", dot=False) if topic else ""
    with st.container(key=f"lv_quiz_q_{qid}"):
        st.markdown(
            '<div class="lv-question-top">'
            f'<span class="lv-question-label">{_esc(label)}</span>'
            f"{topic_html}"
            "</div>"
            f'<div class="lv-question-text">{_esc(q.get("question_text") or "")}</div>',
            unsafe_allow_html=True,
        )
        selected = st.radio(
            f"Select answer for question {number if number is not None else qid}",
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


def _score_ring_html(score: object) -> str:
    """Return the burgundy score ring used as the results' primary visual."""
    pct = max(0.0, min(100.0, _as_float(score, 0.0)))
    radius = 46.0
    circumference = 2.0 * 3.141592653589793 * radius
    offset = circumference * (1.0 - pct / 100.0)
    value = _esc(_fmt_pct(pct, "0%"))
    return (
        f'<svg class="lv-score-ring" viewBox="0 0 120 120" role="img" '
        f'aria-label="Final score {value}">'
        '<circle class="lv-score-ring-track" cx="60" cy="60" r="46"/>'
        '<circle class="lv-score-ring-fill" cx="60" cy="60" r="46" '
        f'stroke-dasharray="{circumference:.2f}" '
        f'stroke-dashoffset="{offset:.2f}" '
        'transform="rotate(-90 60 60)"/>'
        f'<text class="lv-score-ring-value" x="60" y="61" '
        f'text-anchor="middle" dominant-baseline="central">{value}</text>'
        "</svg>"
    )


def quiz_result_summary(
    result: dict,
    quiz_record: dict | None = None,
    *,
    reviewing: bool = False,
) -> None:
    """Render the graded result hero and the four result metrics."""
    score = result.get("score_percentage")
    total = int(_as_float(result.get("total_questions"), 0))
    correct = int(_as_float(result.get("correct_answers"), 0))
    incorrect = int(_as_float(result.get("incorrect_answers"), 0))
    quiz_record = quiz_record or {}
    title = quiz_record.get("title") or "Practice test"
    topic = str(quiz_record.get("topic") or "General").strip() or "General"
    attempt_id = result.get("attempt_id", "—")

    if total <= 0:
        note = "No questions were graded for this attempt."
    elif incorrect == 0:
        note = "Every answer matched the answer key. Review each question below."
    else:
        note = (
            f"{_plural(incorrect, 'answer')} did not match the answer key. "
            "Review each question below."
        )

    kicker = "Reviewing a saved attempt" if reviewing else "Test Results"
    st.markdown(
        '<div class="lv-result-hero">'
        f'<div class="lv-result-score">{_score_ring_html(score)}'
        '<div class="lv-result-score-caption">Final Score</div></div>'
        '<div class="lv-result-main">'
        f'<div class="lv-result-kicker">{_esc(kicker)}</div>'
        f'<div class="lv-result-title">{_esc(title)}</div>'
        '<div class="lv-result-meta">'
        f'{chip(topic, "accent", dot=False)}'
        f"<span>Attempt #{_esc(attempt_id)}</span>"
        f"<span>{correct} of {total} answers correct</span>"
        "</div>"
        f'{progress_bar_html(score, aria_label="Final score")}'
        f'<div class="lv-result-note">{_esc(note)}</div>'
        "</div></div>",
        unsafe_allow_html=True,
    )
    metric_grid(
        [
            {
                "label": "Total Questions",
                "value": str(total),
                "help": "Questions graded in this test",
                "icon": "layers",
            },
            {
                "label": "Correct Answers",
                "value": str(correct),
                "help": "Matched the answer key",
                "icon": "check-circle",
            },
            {
                "label": "Incorrect Answers",
                "value": str(incorrect),
                "help": "Did not match the answer key",
                "icon": "x",
            },
            {
                "label": "Final Score",
                "value": _fmt_pct(score, "0%"),
                "help": "Percentage of correct answers",
                "icon": "target",
            },
        ],
        columns=4,
    )


def _answer_text(question: dict | None, option: object) -> str:
    """Return the stored answer as ``LETTER. option text`` when available."""
    letter = str(option or "").strip()
    if not letter or letter == "—":
        return "Not answered"
    if question:
        text = str(question.get(f"option_{letter.lower()}") or "").strip()
        if text:
            return f"{letter}. {text}"
    return letter


def quiz_question_review_card(
    qr: dict,
    question: dict | None = None,
    number: int | None = None,
) -> None:
    """Render one question review card after a quiz is submitted."""
    is_correct = bool(qr.get("is_correct"))
    tone = "correct" if is_correct else "incorrect"
    status_html = (
        chip("Correct", "success", dot=False, icon="check")
        if is_correct
        else chip("Incorrect", "danger", dot=False, icon="x")
    )
    qid = qr.get("question_id")
    label = f"Question {number}" if number is not None else f"Question {qid}"
    topic = (question or {}).get("topic")
    topic_html = chip(topic, "neutral", dot=False) if topic else ""
    selected = qr.get("selected_option")
    correct = qr.get("correct_option")
    user_answer = _answer_text(question, selected)
    key_answer = _answer_text(question, correct)
    user_tone = "correct" if is_correct else "incorrect"

    parts = [
        f'<div class="lv-review-card lv-review-card--{tone}">',
        '<div class="lv-review-head">'
        '<div class="lv-review-heading">'
        f'<span class="lv-review-number">{_esc(label)}</span>{topic_html}</div>'
        f"{status_html}</div>",
    ]
    if question and question.get("question_text"):
        parts.append(
            f'<div class="lv-review-question">{_esc(question.get("question_text"))}</div>'
        )
    parts.append(
        '<div class="lv-review-answers">'
        f'<div class="lv-review-answer lv-review-answer--{user_tone}">'
        '<span class="lv-review-answer-label">Your answer</span>'
        f'<span class="lv-review-answer-value">{_esc(user_answer)}</span></div>'
        '<div class="lv-review-answer lv-review-answer--key">'
        '<span class="lv-review-answer-label">Correct answer</span>'
        f'<span class="lv-review-answer-value">{_esc(key_answer)}</span></div>'
        "</div>"
    )
    if qr.get("explanation"):
        parts.append(
            '<div class="lv-review-block">'
            '<span class="lv-review-block-label">Explanation</span>'
            f'<div class="lv-review-explanation">{_esc(qr.get("explanation"))}</div>'
            "</div>"
        )
    if qr.get("source_references"):
        parts.append(
            '<div class="lv-review-sources">'
            f'{svg_icon("documents", 13)}'
            '<span class="lv-review-block-label">Source reference</span>'
            f'<span>{_esc(qr.get("source_references"))}</span></div>'
        )
    parts.append("</div>")
    st.markdown("".join(parts), unsafe_allow_html=True)


# ----------------------------------------------------------------------
# Quiz attempt rows (Dashboard & Practice Tests)
# ----------------------------------------------------------------------
def _review_attempt(attempt_id: object, quiz_id: object = None, fallback_title: str = "") -> None:
    """Open a stored attempt in read-only review without touching the active test."""
    from lab2viva.services.quiz_service import QuizService

    quiz = QuizService(db_path=DB_PATH)
    result = quiz.get_attempt_result(attempt_id) if attempt_id is not None else None
    if result is None:
        st.session_state["quiz_flash"] = {
            "kind": "danger",
            "title": "Attempt unavailable",
            "message": "That saved attempt could not be loaded. It may have been removed.",
        }
        st.session_state["review_attempt_id"] = None
    else:
        st.session_state["review_attempt_id"] = result.attempt_id
    st.session_state["_navigate"] = "Practice Tests"
    st.rerun()


def quiz_attempt_card(att: dict, *, allow_review: bool = True) -> None:
    """Render a quiz attempt row with score, correct count, and Review action."""
    attempt_id = att.get("attempt_id")
    if attempt_id is None:
        attempt_id = att.get("id")
    quiz_id = att.get("quiz_id")
    title = att.get("title") or "Practice test"
    total = att.get("total_questions")
    correct = att.get("correct_answers")
    is_graded = (
        att.get("score") is not None
        and total not in (None, "")
        and _as_float(total, 0.0) > 0
    )
    score_value = _as_float(att.get("score"), 0.0) if is_graded else None
    if score_value is None:
        score_tone = "mid"
    elif score_value >= 70:
        score_tone = "good"
    elif score_value >= 50:
        score_tone = "mid"
    else:
        score_tone = "low"
    score_txt = _fmt_pct(att.get("score")) if is_graded else "—"

    meta_bits: list[str] = []
    if att.get("topic"):
        meta_bits.append(str(att.get("topic")))
    when = _format_datetime(att.get("attempted_at"))
    if when:
        meta_bits.append(when)
    if attempt_id is not None:
        meta_bits.append(f"Attempt #{attempt_id}")
    meta_html = " · ".join(_esc(bit) for bit in meta_bits)

    if is_graded:
        correct_txt = str(correct) if correct is not None else "—"
        total_txt = str(total)
        frac_html = (
            f'<span class="lv-quiz-frac-val">{_esc(correct_txt)} / {_esc(total_txt)}</span>'
            '<span class="lv-quiz-score-lbl">correct</span>'
        )
        score_label = "score"
    else:
        frac_html = (
            '<span class="lv-quiz-frac-val lv-quiz-frac-val--muted">Not submitted</span>'
            '<span class="lv-quiz-score-lbl">status</span>'
        )
        score_label = "score"

    row_html = (
        '<div class="lv-quiz-row">'
        '<div class="lv-quiz-main">'
        f'<div class="lv-quiz-title">{_esc(title)}</div>'
        f'<div class="lv-quiz-meta">{meta_html}</div>'
        "</div>"
        f'<div class="lv-quiz-score lv-quiz-score--{score_tone}">'
        f'<span class="lv-quiz-score-val">{_esc(score_txt)}</span>'
        f'<span class="lv-quiz-score-lbl">{_esc(score_label)}</span>'
        "</div>"
        f'<div class="lv-quiz-frac">{frac_html}</div>'
        "</div>"
    )

    with st.container(
        horizontal=True,
        key=f"lv_quiz_row_{attempt_id}",
        vertical_alignment="center",
        gap="small",
    ):
        st.markdown(row_html, unsafe_allow_html=True)
        if allow_review and is_graded and attempt_id is not None:
            if st.button(
                "Review",
                key=f"rowbtn_review_{attempt_id}",
                icon=":material/visibility:",
                type="secondary",
                help="Open this saved attempt in Practice Tests",
            ):
                _review_attempt(attempt_id, quiz_id, title)


# ----------------------------------------------------------------------
# Chat
# ----------------------------------------------------------------------
CHAT_SUGGESTIONS: list[tuple[str, str]] = [
    ("Explain a concept from my uploaded documents", ":material/search:"),
    ("Create a study plan for my upcoming exam", ":material/calendar_month:"),
    ("Generate a practice test", ":material/quiz:"),
    ("Show my academic progress", ":material/monitoring:"),
]

CHAT_INPUT_PLACEHOLDER = "Ask anything about your studies..."


def chat_assistant_header_html() -> str:
    """Return the identity row shown above an assistant reply."""
    return (
        '<div class="lv-chat-speaker">'
        f'<span class="lv-chat-avatar">{svg_icon("sparkles", 16)}</span>'
        '<span class="lv-chat-name">Lab2Viva</span>'
        '<span class="lv-chat-role">Academic assistant</span>'
        "</div>"
    )


def chat_message_card(msg: dict, is_user: bool, index: int | None = None) -> None:
    """Render one conversation message in the AI Chat workspace.

    User messages are right-aligned, restrained burgundy-tinted bubbles.
    Assistant messages sit directly on the canvas with an identity row and
    full Markdown rendering (no oversized bubble).
    """
    slot = f"{index}" if index is not None else "live"
    if is_user:
        content = _esc(msg.get("content") or "")
        with st.container(key=f"lv_chat_user_{slot}"):
            st.markdown(
                '<div class="lv-chat-user-row">'
                '<div class="lv-chat-user">'
                '<div class="lv-chat-user-label">You</div>'
                f'<div class="lv-chat-user-text">{content}</div>'
                "</div></div>",
                unsafe_allow_html=True,
            )
        return

    with st.container(key=f"lv_chat_assistant_{slot}"):
        st.markdown(chat_assistant_header_html(), unsafe_allow_html=True)
        body = (msg.get("content") or "").strip()
        if body:
            st.markdown(body)


def chat_welcome_screen() -> None:
    """Render the empty-conversation welcome area with suggested prompts."""
    st.markdown(
        '<div class="lv-chat-welcome">'
        f'<span class="lv-chat-welcome-icon">{svg_icon("sparkles", 26)}</span>'
        '<div class="lv-chat-welcome-title">Your academic assistant</div>'
        '<p class="lv-chat-welcome-desc">Ask questions about your academic material, '
        "organize your study preparation and test your understanding.</p>"
        "</div>",
        unsafe_allow_html=True,
    )
    st.markdown(
        '<div class="lv-suggest-label">Suggested prompts</div>',
        unsafe_allow_html=True,
    )
    with st.container(key="lv_chat_suggestions"):
        for index, (prompt, icon) in enumerate(CHAT_SUGGESTIONS):
            if st.button(
                prompt,
                key=f"suggest_{index}",
                icon=icon,
                type="secondary",
                width="stretch",
            ):
                st.session_state["_suggested_prompt"] = prompt
                st.rerun()


def agent_activity_row_html(entry: dict) -> str:
    """Return one compact agent tool-activity row (tool, status, summary, error)."""
    status_raw = str(entry.get("status") or ("success" if entry.get("success") else "error"))
    ok = status_raw.lower() in ("success", "succeeded", "ok")
    icon = svg_icon("check", 14) if ok else svg_icon("alert", 14)
    status_html = (
        chip("Success", "success", dot=False)
        if ok
        else chip(_label_for(status_raw), "danger", dot=False)
    )
    error_html = (
        f'<div class="lv-agent-error">{_esc(entry.get("error"))}</div>'
        if entry.get("error")
        else ""
    )
    summary = entry.get("summary") or ""
    summary_html = (
        f'<div class="lv-agent-summary">{_esc(summary)}</div>' if summary else ""
    )
    row_cls = "lv-agent-row" if ok else "lv-agent-row lv-agent-row--error"
    return (
        f'<div class="{row_cls}">'
        f'<span class="lv-agent-icon">{icon}</span>'
        '<div class="lv-agent-body">'
        '<div class="lv-agent-head">'
        f'<span class="lv-agent-tool">{_esc(_label_for(entry.get("tool") or "Tool"))}</span>'
        f"{status_html}</div>"
        f"{summary_html}{error_html}"
        "</div></div>"
    )


def agent_activity_card(entry: dict) -> None:
    """Render one agent tool-activity entry."""
    st.markdown(agent_activity_row_html(entry), unsafe_allow_html=True)


def agent_activity_panel(entries: list[dict]) -> None:
    """Render the compact agent-activity log for the latest reply."""
    if not entries:
        return
    rows = "".join(agent_activity_row_html(entry) for entry in entries)
    ok_count = sum(
        1
        for entry in entries
        if str(entry.get("status") or ("success" if entry.get("success") else "error")).lower()
        in ("success", "succeeded", "ok")
    )
    st.markdown(
        '<div class="lv-agent-log">'
        '<div class="lv-agent-log-head">'
        f'<span class="lv-agent-log-title">{svg_icon("play", 12)} Agent activity</span>'
        f'<span class="lv-agent-log-count">{_esc(_plural(len(entries), "step"))} · '
        f"{ok_count} succeeded</span>"
        "</div>"
        f'<div class="lv-agent-rows">{rows}</div>'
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
                "help": "Scheduled across all study plans",
                "icon": "layers",
            },
            {
                "label": "Completed Sessions",
                "value": str(session_stats.get("completed_sessions", 0)),
                "help": "Marked as complete",
                "icon": "check-circle",
            },
            {
                "label": "Completion Percentage",
                "value": _fmt_pct(session_stats.get("completion_percentage", 0)),
                "help": "Completed share of scheduled sessions",
                "icon": "target",
            },
            {
                "label": "Quiz Attempts",
                "value": str(quiz_stats.get("attempt_count", 0)),
                "help": "Recorded practice test attempts",
                "icon": "quiz",
            },
            {
                "label": "Average Quiz Score",
                "value": _fmt_pct(average) if average is not None else "—",
                "help": "Mean score across recorded attempts",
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
                "help": "Recorded practice test attempts",
                "icon": "layers",
            },
            {
                "label": "Average Score",
                "value": _fmt_pct(average) if average is not None else "—",
                "help": "Mean score across recorded attempts",
                "icon": "target",
            },
            {
                "label": "Best Score",
                "value": _fmt_pct(best) if best is not None else "—",
                "help": "Highest recorded attempt score",
                "icon": "trophy",
            },
        ],
        columns=3,
    )


def study_activity_timeline(
    sessions: list[dict],
    total_count: int | None = None,
) -> None:
    """Render completed study sessions as a compact activity timeline."""
    if not sessions:
        empty_state(
            "No completed study sessions yet.",
            "Complete study sessions in the Study Planner to see them here.",
            icon="check-circle",
            inline=True,
        )
        return

    shown = sessions[:10]
    items: list[str] = []
    for session in shown:
        topic = session.get("topic") or "Untitled session"
        completed_raw = session.get("completed_at")
        when = _format_datetime(completed_raw) if completed_raw else ""
        meta: list[str] = []
        if when:
            meta.append(
                '<span class="lv-timeline-meta-item">'
                f'{svg_icon("check-circle", 13)}<span>Completed {_esc(when)}</span></span>'
            )
        else:
            meta.append(
                '<span class="lv-timeline-meta-item">Completion time not recorded</span>'
            )
        duration = session.get("duration_minutes")
        if duration not in (None, ""):
            meta.append(
                '<span class="lv-timeline-meta-item">'
                f'{svg_icon("clock", 13)}<span>{_esc(_format_minutes(duration))}</span></span>'
            )
        items.append(
            '<div class="lv-timeline-item">'
            f'<span class="lv-timeline-dot" aria-hidden="true">{svg_icon("check", 12)}</span>'
            '<div class="lv-timeline-body">'
            f'<div class="lv-timeline-title">{_esc(topic)}</div>'
            f'<div class="lv-timeline-meta">{"".join(meta)}</div>'
            "</div></div>"
        )

    total = int(_as_float(total_count, len(shown))) if total_count is not None else len(shown)
    footer = ""
    if total > len(shown):
        footer = (
            f'<div class="lv-timeline-foot">Showing the {len(shown)} most recent '
            f"of {total} completed sessions.</div>"
        )
    st.markdown(
        f'<div class="lv-timeline">{"".join(items)}</div>{footer}',
        unsafe_allow_html=True,
    )


def topic_performance_panel(topics: list[dict]) -> None:
    """Render topic-wise accuracy rows inside one compact panel."""
    rows: list[str] = []
    for topic in topics:
        name = topic.get("topic") or "General"
        pct = _as_float(topic.get("score_percentage"), 0.0)
        correct = int(_as_float(topic.get("correct_count"), 0))
        total = int(_as_float(topic.get("question_count"), 0))
        is_weak = pct < 50.0
        status = "Weak" if is_weak else "OK"
        tone = "danger" if is_weak else "success"
        rows.append(
            '<div class="lv-topic-row">'
            '<div class="lv-topic-main">'
            '<div class="lv-topic-head">'
            f'<div class="lv-topic-name">{_esc(name)}</div>'
            '<div class="lv-topic-side">'
            f'<span class="lv-topic-score">{_esc(_fmt_pct(pct))}</span>'
            f"{chip(status, tone, dot=False)}</div></div>"
            f'<div class="lv-topic-meta">{correct} correct of {total} answered questions</div>'
            '<div class="lv-topic-bar">'
            f'{progress_bar_html(pct, aria_label=f"{name} accuracy")}'
            "</div></div></div>"
        )
    st.markdown(
        f'<div class="lv-topic-panel">{"".join(rows)}</div>',
        unsafe_allow_html=True,
    )


def weak_topics_panel(weak_topics: list[dict]) -> None:
    """Render the weak-topic callout panel (existing <50% classification)."""
    rows: list[str] = []
    for topic in weak_topics:
        name = topic.get("topic") or "General"
        pct = _as_float(topic.get("score_percentage"), 0.0)
        correct = int(_as_float(topic.get("correct_count"), 0))
        total = int(_as_float(topic.get("question_count"), 0))
        rows.append(
            '<div class="lv-weak-row">'
            '<div class="lv-weak-main">'
            f'<div class="lv-weak-title">{_esc(name)}</div>'
            f'<div class="lv-weak-meta">{correct} of {total} answered questions correct</div>'
            "</div>"
            f'<span class="lv-weak-score">{_esc(_fmt_pct(pct))}</span>'
            "</div>"
        )
    st.markdown(
        '<div class="lv-weak-panel">'
        '<div class="lv-weak-intro">'
        f'{svg_icon("target", 15)}'
        "<span>Topics below 50% accuracy across at least two answered questions. "
        "Use these to decide what to revise next.</span></div>"
        f'<div class="lv-weak-list">{"".join(rows)}</div>'
        "</div>",
        unsafe_allow_html=True,
    )


def _score_chart_svg(
    attempts: list[dict],
    *,
    width: float,
    height: float,
    left: float,
    right: float,
    top: float,
    bottom: float,
    compact: bool,
) -> str:
    """Return one responsive SVG score-history chart (desktop or compact)."""
    count = len(attempts)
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
        ty = top + plot_h * (1 - tick / 100.0)
        grid_svg.append(
            f'<line class="lv-chart-grid" x1="{left:.1f}" y1="{ty:.1f}" '
            f'x2="{width - right:.1f}" y2="{ty:.1f}"/>'
        )
        grid_svg.append(
            f'<text class="lv-chart-axis-label" x="{left - 8:.1f}" '
            f'y="{ty + 3.5:.1f}" text-anchor="end">{tick}%</text>'
        )

    if compact:
        if count <= 5:
            label_indices = list(range(count))
            value_indices = set(range(count))
        else:
            label_indices = sorted(
                {round(i * (count - 1) / 3) for i in range(4)}
            )
            value_indices = {count - 1}
    else:
        if count <= 7:
            label_indices = list(range(count))
        else:
            label_indices = sorted(
                {round(i * (count - 1) / 5) for i in range(6)}
            )
        value_indices = set(range(count)) if count <= 9 else {count - 1}

    dots_svg: list[str] = []
    xlabels_svg: list[str] = []
    for idx, (x, y, score) in enumerate(points):
        parsed = _parse_date(attempts[idx].get("attempted_at"))
        raw_date = str(attempts[idx].get("attempted_at") or "")
        when_label = parsed.strftime("%d %b %Y") if parsed else raw_date[:10]
        short_label = parsed.strftime("%d %b") if parsed else (raw_date[:10] or f"#{idx + 1}")
        is_latest = idx == count - 1
        dot_cls = "lv-chart-dot lv-chart-dot--latest" if is_latest else "lv-chart-dot"
        radius = 5.0 if is_latest else 4.2
        dots_svg.append(
            f'<circle class="{dot_cls}" cx="{x:.1f}" cy="{y:.1f}" r="{radius}">'
            f"<title>{_esc(when_label or f'Attempt {idx + 1}')} — {_esc(_fmt_pct(score))}</title></circle>"
        )
        if idx in value_indices:
            if compact and count > 1 and idx == count - 1:
                vanchor = "end"
            elif compact and count > 1 and idx == 0:
                vanchor = "start"
            else:
                vanchor = "middle"
            dots_svg.append(
                f'<text class="lv-chart-value" x="{x:.1f}" y="{y - 10:.1f}" '
                f'text-anchor="{vanchor}">{_esc(_fmt_pct(score))}</text>'
            )
        if idx in label_indices:
            if compact and count > 1 and idx == 0:
                xanchor = "start"
            elif compact and count > 1 and idx == count - 1:
                xanchor = "end"
            else:
                xanchor = "middle"
            xlabels_svg.append(
                f'<text class="lv-chart-x-label" x="{x:.1f}" y="{height - 10:.1f}" '
                f'text-anchor="{xanchor}">{_esc(short_label)}</text>'
            )

    variant = "compact" if compact else "desktop"
    gradient_id = "lvScoreFillCompact" if compact else "lvScoreFill"
    aria = f"Quiz score history line chart across {_plural(count, 'graded attempt')}"
    return (
        f'<svg class="lv-chart-svg lv-chart-svg--{variant}" '
        f'viewBox="0 0 {int(width)} {int(height)}" role="img" '
        f'aria-label="{_esc(aria)}">'
        "<defs>"
        f'<linearGradient id="{gradient_id}" x1="0" y1="0" x2="0" y2="1">'
        '<stop offset="0%" stop-color="#963F50" stop-opacity="0.20"/>'
        '<stop offset="100%" stop-color="#963F50" stop-opacity="0.02"/>'
        "</linearGradient></defs>"
        f'{"".join(grid_svg)}'
        f'<path class="lv-chart-area" fill="url(#{gradient_id})" d="{area_d}"/>'
        f'<path class="lv-chart-line" d="{line_d}"/>'
        f'{"".join(dots_svg)}'
        f'{"".join(xlabels_svg)}'
        "</svg>"
    )


def quiz_score_history_section(attempts: list[dict]) -> None:
    """Render the chronological quiz score history chart (responsive SVG)."""
    if not attempts:
        empty_state(
            "No graded quiz attempts yet.",
            "Submit a practice test in Practice Tests to start your score history.",
            icon="chart",
        )
        return

    count = len(attempts)
    desktop_svg = _score_chart_svg(
        attempts,
        width=680.0,
        height=240.0,
        left=48.0,
        right=22.0,
        top=24.0,
        bottom=38.0,
        compact=False,
    )
    compact_svg = _score_chart_svg(
        attempts,
        width=340.0,
        height=226.0,
        left=36.0,
        right=12.0,
        top=24.0,
        bottom=30.0,
        compact=True,
    )
    chart_html = (
        '<div class="lv-chart-card">'
        '<div class="lv-chart-head">'
        "<div>"
        '<div class="lv-chart-title">Score History</div>'
        '<div class="lv-chart-sub">Every graded attempt in chronological order</div>'
        "</div>"
        '<div class="lv-chart-legend"><span class="lv-chart-swatch"></span>Score (%)</div>'
        "</div>"
        f'<div class="lv-chart-view lv-chart-view--desktop">{desktop_svg}</div>'
        f'<div class="lv-chart-view lv-chart-view--compact">{compact_svg}</div>'
        "</div>"
    )
    st.markdown(chart_html, unsafe_allow_html=True)
