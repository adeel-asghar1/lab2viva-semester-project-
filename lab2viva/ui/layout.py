"""Lab2Viva application shell — UI Rebuild 3.0 (Burgundy + Stone).

Responsibilities:
- Page configuration and single stylesheet injection.
- HTML-safe page headers and section headings.
- Sidebar: brand, one native navigation system, compact AI status panel.
- Session-state bootstrap.

All visual styling lives in :mod:`lab2viva.ui.styles`; this module only emits
semantic class names defined there.
"""

from __future__ import annotations

import html
import uuid

import streamlit as st

from lab2viva.config import get_settings
from lab2viva.ui.icons import NAV_ICONS, brand_mark, svg_icon
from lab2viva.ui.styles import get_css

PAGES: list[str] = [
    "Dashboard",
    "Documents",
    "AI Chat",
    "Study Planner",
    "Practice Tests",
    "Progress",
]

# Legacy page-name -> inline icon registry (kept for backwards compatibility).
PAGE_ICONS: dict[str, str] = {
    "Dashboard": "dashboard",
    "Documents": "documents",
    "AI Chat": "chat",
    "Study Planner": "calendar-days",
    "Practice Tests": "quiz",
    "Progress": "chart",
}


def _esc(value: object) -> str:
    return html.escape(str(value), quote=True)


def _slug(page: str) -> str:
    return page.strip().lower().replace(" ", "_")


def page_config() -> None:
    """Configure Streamlit page settings."""
    st.set_page_config(
        page_title="Lab2Viva",
        layout="wide",
        initial_sidebar_state="auto",
    )


def apply_theme() -> None:
    """Inject the global design-system stylesheet (single source of truth)."""
    st.markdown(get_css(), unsafe_allow_html=True)


# ----------------------------------------------------------------------
# Headers
# ----------------------------------------------------------------------
def header(
    title: str,
    description: str = "",
    *,
    eyebrow: str | None = None,
    meta: str | None = None,
    meta_icon: str = "calendar",
) -> None:
    """Render the page header: optional eyebrow, title, description and meta pill."""
    eyebrow_html = (
        f'<div class="lv-eyebrow">{_esc(eyebrow)}</div>' if eyebrow else ""
    )
    desc_html = (
        f'<p class="lv-page-desc">{_esc(description)}</p>' if description else ""
    )
    meta_html = (
        '<div class="lv-page-meta">'
        f'{svg_icon(meta_icon, 14)}<span>{_esc(meta)}</span>'
        "</div>"
        if meta
        else ""
    )
    st.markdown(
        '<div class="lv-page-header">'
        f'<div class="lv-page-header-main">{eyebrow_html}'
        f'<h1 class="lv-page-title">{_esc(title)}</h1>{desc_html}</div>'
        f"{meta_html}"
        "</div>",
        unsafe_allow_html=True,
    )


def section_heading(text: str, sub: str | None = None) -> None:
    """Render a section heading with an optional supporting line."""
    sub_html = f'<p class="lv-section-sub">{_esc(sub)}</p>' if sub else ""
    st.markdown(
        f'<h2 class="lv-section-title">{_esc(text)}</h2>{sub_html}',
        unsafe_allow_html=True,
    )


# ----------------------------------------------------------------------
# Sidebar
# ----------------------------------------------------------------------
def sidebar() -> str:
    """Render the sidebar (brand, navigation, AI status) and return the page."""
    if "_selected_page" not in st.session_state:
        st.session_state["_selected_page"] = PAGES[0]

    # Programmatic navigation (e.g. "Open Study Planner", "Review" buttons).
    # Handled exactly once per run, before the navigation buttons render.
    pending = st.session_state.pop("_navigate", None)
    if pending in PAGES:
        st.session_state["_selected_page"] = pending

    settings = get_settings()
    ai_ready = bool(settings.get("openrouter_api_key"))

    with st.sidebar:
        # Brand area
        st.markdown(
            '<div class="lv-brand">'
            f'<span class="lv-brand-mark">{brand_mark(36)}</span>'
            '<div class="lv-brand-text">'
            '<span class="lv-brand-name">Lab2Viva</span>'
            '<span class="lv-brand-tag">AI Study Companion</span>'
            "</div>"
            "</div>",
            unsafe_allow_html=True,
        )

        st.markdown('<div class="lv-nav-label">Menu</div>', unsafe_allow_html=True)

        # ONE navigation system: six native buttons, icon on the left.
        for page in PAGES:
            is_active = page == st.session_state["_selected_page"]
            clicked = st.button(
                page,
                key=f"nav_{_slug(page)}",
                icon=NAV_ICONS[page],
                type="primary" if is_active else "tertiary",
                width="stretch",
            )
            if clicked and not is_active:
                st.session_state["_selected_page"] = page
                st.rerun()

        # Compact AI status panel — pushed to the bottom by CSS.
        if ai_ready:
            panel = (
                '<div class="lv-ai-panel lv-ai-panel--ready">'
                '<div class="lv-ai-head"><span class="lv-ai-dot"></span>'
                '<span class="lv-ai-title">AI ready</span></div>'
                '<div class="lv-ai-note">OpenRouter is connected. '
                "AI chat, planner, and practice tests are available.</div>"
                "</div>"
            )
        else:
            panel = (
                '<div class="lv-ai-panel lv-ai-panel--setup">'
                '<div class="lv-ai-head"><span class="lv-ai-dot"></span>'
                '<span class="lv-ai-title">AI setup required</span></div>'
                '<div class="lv-ai-note">Add OPENROUTER_API_KEY to .env to '
                "enable AI chat, planner, and practice tests.</div>"
                "</div>"
            )
        st.markdown(panel, unsafe_allow_html=True)

    return st.session_state["_selected_page"]


# ----------------------------------------------------------------------
# Legacy layout helpers (kept as safe no-ops)
# ----------------------------------------------------------------------
def content_wrapper() -> None:
    """Deprecated: the main block container now controls page width/padding."""


def content_close() -> None:
    """Deprecated counterpart to :func:`content_wrapper`."""


def section_divider() -> None:
    """Render a subtle horizontal divider between page sections."""
    st.markdown('<div class="lv-divider" role="presentation"></div>', unsafe_allow_html=True)


# ----------------------------------------------------------------------
# Session state
# ----------------------------------------------------------------------
def new_session_state(key: str, default: object) -> None:
    """Initialize a session-state key if it is not already set."""
    if key not in st.session_state:
        st.session_state[key] = default


def init_session() -> None:
    """Initialize default session-state values used across pages."""
    new_session_state("_selected_page", PAGES[0])
    new_session_state("_navigate", None)
    new_session_state("conversation_id", str(uuid.uuid4()))
    new_session_state("agent_activity", [])
    new_session_state("quiz_generated", False)
    new_session_state("quiz_id", None)
    new_session_state("safe_questions", [])
    new_session_state("current_attempt_id", None)
    new_session_state("quiz_submitted", False)
    new_session_state("quiz_result", None)
    new_session_state("quiz_answers", {})
    new_session_state("review_attempt_id", None)
    new_session_state("quiz_flash", None)
    new_session_state("current_plan_id", None)
    new_session_state("_upload_nonce", 0)
    new_session_state("_flash", [])
