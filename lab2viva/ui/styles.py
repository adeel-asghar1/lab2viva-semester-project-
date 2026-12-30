"""Lab2Viva visual design system — UI Rebuild 3.0 (Burgundy + Stone).

Single source of truth for the presentation layer:

* Design tokens live in :mod:`lab2viva.ui.tokens` and are exposed as CSS custom
  properties (``--lv-*``) through :func:`css_variables`.
* All component and Streamlit override styles live in the ``_CSS`` string below
  and are injected once per run by :func:`get_css`.

Rules for this file:
- Every selector appears once (grouped where behaviour is shared).
- No CSS is passed around as text from pages/components; they only use the
  ``lv-*`` class names defined here.
- ``font-family`` is never applied to ``[class*="st-"]`` so the bundled
  Material Symbols Rounded icon font keeps working.
"""

from __future__ import annotations

from lab2viva.ui.tokens import (
    BORDER,
    BORDER_LIGHT,
    BORDER_STRONG,
    CARD_SURFACE,
    ERROR,
    ERROR_BG,
    ERROR_BORDER,
    MAIN_BACKGROUND,
    MAIN_TEXT,
    PRIMARY,
    PRIMARY_ACTIVE,
    PRIMARY_HOVER,
    RADIUS_BADGE,
    RADIUS_CARD,
    RADIUS_MD,
    RADIUS_SM,
    SECONDARY_TEXT,
    SHADOW_CARD,
    SHADOW_HOVER,
    SOFT_ACCENT,
    SOFT_ACCENT_STRONG,
    SOFT_SURFACE,
    SUCCESS,
    SUCCESS_BG,
    SUCCESS_BORDER,
    SURFACE_VARIANT,
    TEXT_MEDIUM,
    WARNING,
    WARNING_BG,
    WARNING_BORDER,
    css_variables,
)

# ----------------------------------------------------------------------
# Backwards-compatible token aliases (older code imports these names)
# ----------------------------------------------------------------------
PRIMARY_ACCENT = PRIMARY
PRIMARY_ACCENT_HOVER = PRIMARY_HOVER
WARNING_TEXT = WARNING
SECONDARY_TEXT_COLOR = SECONDARY_TEXT
CARD_BG = CARD_SURFACE
RADIUS_SMALL = RADIUS_SM
RADIUS_MEDIUM = RADIUS_MD
RADIUS_LARGE = RADIUS_CARD
RADIUS_PILL = RADIUS_BADGE

# Status tokens used by components
SUCCESS_TEXT = "#215A41"
WARNING_TEXT_STRONG = "#75540F"
ERROR_TEXT = "#8E332B"
INFO_BG = "#F7F1F2"
INFO_BORDER = "#E9DCDE"
INFO_TEXT = "#6A4B54"


_CSS = r"""
/* ==================================================================
   1. Base & typography
   ================================================================== */
__VARS__

*, *::before, *::after { box-sizing: border-box; }

html, body {
    background: var(--lv-bg);
    color: var(--lv-text);
    font-family: var(--lv-font);
    -webkit-font-smoothing: antialiased;
    -moz-osx-font-smoothing: grayscale;
    text-rendering: optimizeLegibility;
}

body { margin: 0; }

.stApp {
    background: var(--lv-bg);
    color: var(--lv-text);
    font-family: var(--lv-font);
}

/* Text elements inherit the Inter-first stack. Never target [class*="st-"]. */
.stApp button, .stApp input, .stApp textarea, .stApp select, .stApp label,
[data-testid="stMarkdownContainer"], [data-testid="stMarkdownContainer"] *,
[data-testid="stWidgetLabel"], [data-testid="stWidgetLabel"] *,
[data-testid="stFileUploaderDropzoneInstructions"] * {
    font-family: var(--lv-font);
}

[data-testid="stMarkdownContainer"] code,
[data-testid="stMarkdownContainer"] pre,
[data-testid="stMarkdownContainer"] kbd {
    font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
}

/* Custom HTML blocks: Streamlit offsets the last markdown block by -1rem.
   Cancel that for our own components so their container reserves the full
   visual height (prevents following widgets from overlapping). */
[data-testid="stMarkdownContainer"]:has([class*="lv-"]),
[data-testid="stMarkdownContainer"]:has([id^="lv-"]) {
    margin-bottom: 0 !important;
}

/* Bundled Material Symbols Rounded must keep its ligature font. */
[data-testid="stIconMaterial"] {
    font-family: "Material Symbols Rounded" !important;
    font-feature-settings: "liga";
    -webkit-font-feature-settings: "liga";
    font-style: normal;
}

::selection { background: var(--lv-primary-soft-strong); color: var(--lv-text-strong); }

[data-testid="stMarkdownContainer"] p { font-size: 14.5px; line-height: 1.55; }
[data-testid="stMarkdownContainer"] li { font-size: 14px; line-height: 1.55; }
[data-testid="stMarkdownContainer"] a { color: var(--lv-primary); text-decoration: none; }
[data-testid="stMarkdownContainer"] a:hover { text-decoration: underline; }
[data-testid="stMarkdownContainer"] strong { color: var(--lv-text-strong); font-weight: 650; }

[data-testid="stCaptionContainer"], .stCaption {
    color: var(--lv-text-medium) !important;
    font-size: 12px !important;
}
[data-testid="stCaptionContainer"] p { font-size: 12px !important; color: var(--lv-text-medium); margin: 0; }

.lv-icon { flex: 0 0 auto; display: inline-block; vertical-align: middle; }

/* ==================================================================
   2. Application shell
   ================================================================== */
[data-testid="stAppViewContainer"] { background: var(--lv-bg); }

[data-testid="stHeader"] {
    background: transparent !important;
    height: 0 !important;
    min-height: 0 !important;
    pointer-events: none !important;
    z-index: 999990;
}
[data-testid="stHeader"] button { pointer-events: auto; }
[data-testid="stToolbar"] { pointer-events: none; }
[data-testid="stToolbarActions"],
[data-testid="stAppDeployButton"],
[data-testid="stMainMenu"],
[data-testid="stStatusWidget"] { display: none !important; }

[data-testid="stExpandSidebarButton"] {
    position: fixed !important;
    top: 14px;
    left: 14px;
    width: 38px;
    height: 38px;
    min-height: 38px;
    padding: 0;
    display: inline-flex !important;
    align-items: center;
    justify-content: center;
    border-radius: 10px;
    background: var(--lv-card) !important;
    border: 1px solid var(--lv-border) !important;
    color: var(--lv-text-body) !important;
    box-shadow: 0 2px 4px rgba(40, 35, 38, 0.08), 0 6px 16px rgba(40, 35, 38, 0.12);
    transition: background 0.15s ease, border-color 0.15s ease, color 0.15s ease;
    z-index: 1000002;
}
[data-testid="stExpandSidebarButton"]:hover {
    background: var(--lv-primary-soft) !important;
    border-color: #E3CED3 !important;
    color: var(--lv-primary) !important;
}
[data-testid="stExpandSidebarButton"] [data-testid="stIconMaterial"] { font-size: 20px; }

[data-testid="stMain"] { background: transparent; }

[data-testid="stMainBlockContainer"] {
    width: 100% !important;
    max-width: var(--lv-content-max) !important;
    margin: 0 auto !important;
    padding: 34px 36px 64px 36px !important;
}

[data-testid="stMainBlockContainer"] > [data-testid="stVerticalBlock"],
[data-testid="stMainBlockContainer"] > div > [data-testid="stVerticalBlock"] {
    gap: 0.9rem;
}

/* Keep content clear of the floating "expand sidebar" button when collapsed. */
.stApp:has([data-testid="stSidebar"][data-collapsed="true"]) [data-testid="stMainBlockContainer"] {
    padding-top: 68px !important;
}

/* ==================================================================
   3. Sidebar
   ================================================================== */
[data-testid="stSidebar"] {
    background: var(--lv-sidebar) !important;
    border-right: 1px solid var(--lv-border);
    width: var(--lv-sidebar-w) !important;
    min-width: var(--lv-sidebar-w) !important;
    max-width: var(--lv-sidebar-w) !important;
    transform: none !important;
    overflow: hidden;
}
[data-testid="stSidebar"][data-collapsed="true"] {
    width: 0 !important;
    min-width: 0 !important;
    max-width: 0 !important;
    margin-left: 0 !important;
    border-right: none;
}
[data-testid="stSidebar"][data-collapsed="true"] [data-testid="stSidebarContent"] { display: none !important; }
[data-testid="stSidebarResizeHandle"] { display: none !important; }

[data-testid="stSidebarContent"] {
    background: transparent !important;
    padding: 0 !important;
    height: 100% !important;
    display: flex;
    flex-direction: column;
    overflow: hidden !important;
}

[data-testid="stSidebarHeader"] {
    height: 0 !important;
    min-height: 0 !important;
    margin: 0 !important;
    padding: 0 !important;
    position: relative;
    flex: 0 0 auto;
}
[data-testid="stLogoSpacer"] { display: none !important; }
[data-testid="stSidebarCollapseButton"] {
    position: absolute;
    top: 20px;
    right: 12px;
    left: auto;
    margin: 0 !important;
    z-index: 20;
}
[data-testid="stSidebarCollapseButton"] button {
    width: 30px;
    height: 30px;
    min-height: 30px;
    padding: 0;
    border: none;
    border-radius: 8px;
    background: transparent;
    color: var(--lv-text-muted) !important;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    box-shadow: none;
}
[data-testid="stSidebarCollapseButton"] button:hover {
    background: var(--lv-primary-soft) !important;
    color: var(--lv-primary) !important;
}
[data-testid="stSidebarCollapseButton"] [data-testid="stIconMaterial"] { font-size: 20px; }

[data-testid="stSidebarUserContent"] {
    flex: 1 1 auto;
    min-height: 0;
    padding: 0 !important;
    display: flex;
    flex-direction: column;
    overflow: hidden;
}
[data-testid="stSidebarUserContent"] > div {
    flex: 1 1 auto;
    min-height: 0;
    display: flex;
    flex-direction: column;
}
[data-testid="stSidebarUserContent"] > div > [data-testid="stVerticalBlock"] {
    flex: 1 1 auto;
    min-height: 0;
    display: flex;
    flex-direction: column;
    gap: 2px;
    padding: 22px 14px 16px 14px;
    overflow-y: auto;
    overflow-x: hidden;
    scrollbar-width: thin;
    scrollbar-color: #DCCFD2 transparent;
}
[data-testid="stSidebarUserContent"] > div > [data-testid="stVerticalBlock"] > [data-testid="stElementContainer"]:last-child {
    margin-top: auto;
    padding-top: 16px;
}

/* Brand */
.lv-brand {
    display: flex;
    align-items: center;
    gap: 10px;
    padding: 2px 30px 0 6px;
    margin-bottom: 20px;
}
.lv-brand-text { display: flex; flex-direction: column; min-width: 0; }
.lv-brand-name {
    font-size: 19px;
    font-weight: 700;
    letter-spacing: -0.025em;
    line-height: 1.15;
    color: var(--lv-text-strong);
}
.lv-brand-tag {
    font-size: 11.5px;
    font-weight: 500;
    color: var(--lv-text-medium);
    line-height: 1.3;
    margin-top: 1px;
    white-space: nowrap;
}

.lv-nav-label {
    font-size: 10.5px;
    font-weight: 650;
    letter-spacing: 0.1em;
    text-transform: uppercase;
    color: var(--lv-text-muted);
    padding: 0 10px;
    margin: 0 0 6px 0;
}

/* Navigation: six native buttons, styled by key prefix */
[data-testid="stSidebar"] [class*="st-key-nav_"] { margin: 0 !important; }
[data-testid="stSidebar"] [class*="st-key-nav_"] button {
    width: 100%;
    height: 44px;
    min-height: 44px;
    padding: 0 12px !important;
    display: inline-flex;
    align-items: center;
    justify-content: flex-start !important;
    border-radius: 10px;
    border: 1px solid transparent;
    background: transparent;
    color: var(--lv-text-body);
    font-size: 14px;
    font-weight: 525;
    box-shadow: none;
    transition: background 0.15s ease, color 0.15s ease, border-color 0.15s ease;
}
[data-testid="stSidebar"] [class*="st-key-nav_"] button > div {
    width: 100%;
    justify-content: flex-start !important;
    gap: 10px;
}
[data-testid="stSidebar"] [class*="st-key-nav_"] button [data-has-shortcut] {
    width: 100%;
    justify-content: flex-start !important;
    gap: 11px;
}
[data-testid="stSidebar"] [class*="st-key-nav_"] button [data-testid="stMarkdownContainer"] { text-align: left; }
[data-testid="stSidebar"] [class*="st-key-nav_"] button [data-testid="stIconMaterial"] {
    font-size: 20px;
    color: inherit;
}
[data-testid="stSidebar"] [class*="st-key-nav_"] button:hover {
    background: var(--lv-surface);
    color: var(--lv-text-strong);
    border-color: transparent;
}
[data-testid="stSidebar"] [class*="st-key-nav_"] button[kind="primary"] {
    background: var(--lv-primary-soft);
    color: var(--lv-primary);
    font-weight: 650;
}
[data-testid="stSidebar"] [class*="st-key-nav_"] button[kind="primary"]:hover {
    background: var(--lv-primary-soft-strong);
    color: var(--lv-primary-hover);
}

/* AI status panel */
.lv-ai-panel {
    background: var(--lv-card);
    border: 1px solid var(--lv-border);
    border-radius: 12px;
    padding: 11px 12px;
    box-shadow: 0 1px 2px rgba(40, 35, 38, 0.04);
}
.lv-ai-head { display: flex; align-items: center; gap: 8px; }
.lv-ai-dot { width: 8px; height: 8px; border-radius: 50%; flex: 0 0 auto; }
.lv-ai-panel--ready .lv-ai-dot {
    background: var(--lv-success);
    box-shadow: 0 0 0 3px rgba(46, 125, 91, 0.14);
}
.lv-ai-panel--setup .lv-ai-dot {
    background: #C2B2B6;
    box-shadow: 0 0 0 3px rgba(150, 135, 139, 0.14);
}
.lv-ai-title { font-size: 13px; font-weight: 650; color: var(--lv-text-strong); line-height: 1.2; }
.lv-ai-note {
    font-size: 11.5px;
    line-height: 1.45;
    color: var(--lv-text-medium);
    margin: 4px 0 0 16px;
}

/* ==================================================================
   4. Page header & section headings
   ================================================================== */
.lv-page-header {
    display: flex;
    align-items: flex-start;
    justify-content: space-between;
    gap: 18px;
    margin: 2px 0 6px 0;
}
.lv-page-header-main { min-width: 0; }
.lv-eyebrow {
    font-size: 11px;
    font-weight: 650;
    letter-spacing: 0.11em;
    text-transform: uppercase;
    color: var(--lv-primary);
    margin: 0 0 7px 0;
    display: flex;
    align-items: center;
    gap: 7px;
}
.lv-eyebrow::before {
    content: "";
    width: 14px;
    height: 2px;
    border-radius: 2px;
    background: var(--lv-primary);
    opacity: 0.65;
}
[data-testid="stMarkdownContainer"] h1.lv-page-title {
    font-size: 30px;
    font-weight: 700;
    line-height: 1.16;
    letter-spacing: -0.028em;
    color: var(--lv-text-strong);
    margin: 0;
    padding: 0;
}
.lv-page-desc {
    font-size: 14.5px;
    line-height: 1.5;
    color: var(--lv-text-medium);
    margin: 8px 0 0 0;
    max-width: 620px;
}
.lv-page-meta {
    flex: 0 0 auto;
    display: inline-flex;
    align-items: center;
    gap: 7px;
    padding: 7px 12px;
    margin-top: 6px;
    background: var(--lv-card);
    border: 1px solid var(--lv-border);
    border-radius: 999px;
    font-size: 12.5px;
    font-weight: 550;
    color: var(--lv-text-body);
    white-space: nowrap;
    box-shadow: 0 1px 2px rgba(40, 35, 38, 0.03);
}
.lv-page-meta .lv-icon { color: var(--lv-primary); }

[data-testid="stMarkdownContainer"] h2.lv-section-title {
    font-size: 19px;
    font-weight: 660;
    line-height: 1.3;
    letter-spacing: -0.015em;
    color: var(--lv-text-strong);
    margin: 0;
    padding: 0;
    display: flex;
    align-items: center;
    gap: 9px;
}
[data-testid="stMarkdownContainer"] h2.lv-section-title::before {
    content: "";
    width: 4px;
    height: 16px;
    border-radius: 4px;
    background: var(--lv-primary);
    flex: 0 0 auto;
}
.lv-section-sub {
    font-size: 12.5px;
    line-height: 1.45;
    color: var(--lv-text-medium);
    margin: 4px 0 0 13px;
}

.lv-divider {
    height: 1px;
    width: 100%;
    background: var(--lv-border-light);
    border: none;
    margin: 4px 0;
}

/* ==================================================================
   5. Cards
   ================================================================== */
.lv-card {
    background: var(--lv-card);
    border: 1px solid var(--lv-border);
    border-radius: var(--lv-radius-lg);
    padding: 20px;
    box-shadow: var(--lv-shadow-card);
}

[class*="st-key-lv_card_"] {
    background: var(--lv-card);
    border: 1px solid var(--lv-border);
    border-radius: var(--lv-radius-lg);
    padding: 20px;
    box-shadow: var(--lv-shadow-card);
    gap: 0.8rem !important;
}

/* A card that is the only content of a column stretches to equal height. */
[data-testid="stColumn"] > [data-testid="stVerticalBlock"] { height: 100%; }
[data-testid="stColumn"] > [data-testid="stVerticalBlock"] > div:only-child { height: 100%; }
[data-testid="stColumn"] > [data-testid="stVerticalBlock"] > div:only-child
    > [class*="st-key-lv_card_"]:only-child { height: 100%; }

.lv-card-head {
    display: flex;
    align-items: flex-start;
    justify-content: space-between;
    gap: 12px;
}
.lv-card-title {
    font-size: 16px;
    font-weight: 650;
    letter-spacing: -0.012em;
    line-height: 1.3;
    color: var(--lv-text-strong);
    margin: 0;
}
.lv-card-sub {
    font-size: 12.5px;
    line-height: 1.45;
    color: var(--lv-text-medium);
    margin: 3px 0 0 0;
}

/* ==================================================================
   6. Metric cards
   ================================================================== */
.lv-metric-grid {
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 14px;
    width: 100%;
}
.lv-cols-5 { grid-template-columns: repeat(5, minmax(0, 1fr)); }
.lv-cols-4 { grid-template-columns: repeat(4, minmax(0, 1fr)); }
.lv-cols-3 { grid-template-columns: repeat(3, minmax(0, 1fr)); }

.lv-metric-card {
    background: var(--lv-card);
    border: 1px solid var(--lv-border);
    border-radius: var(--lv-radius-lg);
    padding: 15px 15px 14px 15px;
    box-shadow: var(--lv-shadow-card);
    display: flex;
    flex-direction: column;
    min-width: 0;
    transition: border-color 0.15s ease, box-shadow 0.15s ease;
}
.lv-metric-card:hover {
    border-color: #DFCFD3;
    box-shadow: 0 4px 14px rgba(40, 35, 38, 0.06);
}
.lv-metric-head {
    display: flex;
    align-items: center;
    gap: 9px;
    min-height: 32px;
    margin-bottom: 10px;
}
.lv-metric-icon {
    width: 32px;
    height: 32px;
    flex: 0 0 auto;
    border-radius: 10px;
    background: var(--lv-primary-soft);
    color: var(--lv-primary);
    display: inline-flex;
    align-items: center;
    justify-content: center;
}
.lv-metric-label {
    font-size: 12px;
    font-weight: 600;
    line-height: 1.25;
    color: var(--lv-text-medium);
    letter-spacing: 0.005em;
}
.lv-metric-value {
    font-size: 29px;
    font-weight: 700;
    line-height: 1.05;
    letter-spacing: -0.03em;
    color: var(--lv-text-strong);
    font-variant-numeric: tabular-nums;
}
.lv-metric-help {
    font-size: 11.5px;
    line-height: 1.35;
    color: var(--lv-text-muted);
    margin-top: 6px;
}

/* ==================================================================
   7. Chips & status indicators
   ================================================================== */
.lv-chip {
    display: inline-flex;
    align-items: center;
    gap: 5px;
    padding: 3px 9px;
    border-radius: 999px;
    border: 1px solid transparent;
    font-size: 11.5px;
    font-weight: 600;
    line-height: 1.35;
    letter-spacing: 0.005em;
    white-space: nowrap;
    vertical-align: middle;
}
.lv-chip-dot { width: 6px; height: 6px; border-radius: 50%; background: currentColor; flex: 0 0 auto; }
.lv-chip--success { background: var(--lv-success-bg); color: #23664A; border-color: var(--lv-success-border); }
.lv-chip--warning { background: var(--lv-warning-bg); color: #77560F; border-color: var(--lv-warning-border); }
.lv-chip--danger { background: var(--lv-danger-bg); color: #8E332B; border-color: var(--lv-danger-border); }
.lv-chip--neutral { background: var(--lv-surface); color: var(--lv-text-medium); border-color: var(--lv-border); }
.lv-chip--accent { background: var(--lv-primary-soft); color: var(--lv-primary); border-color: #E6D1D6; }
.lv-chip--outline { background: var(--lv-card); color: var(--lv-text-body); border-color: var(--lv-border); }

.lv-status-text {
    display: inline-flex;
    align-items: center;
    gap: 5px;
    font-size: 11.5px;
    font-weight: 550;
    color: var(--lv-text-medium);
    white-space: nowrap;
}
.lv-status-dot { width: 6px; height: 6px; border-radius: 50%; background: #C2A9AF; flex: 0 0 auto; }

/* ==================================================================
   8. Buttons (native Streamlit buttons)
   ================================================================== */
.stApp button[kind="primary"],
.stApp button[kind="primaryFormSubmit"] {
    background: var(--lv-primary);
    border: 1px solid var(--lv-primary);
    color: #FFFFFF;
    font-size: 13.5px;
    font-weight: 600;
    line-height: 1.2;
    border-radius: 10px;
    padding: 9px 16px;
    min-height: 40px;
    box-shadow: 0 1px 2px rgba(40, 35, 38, 0.08);
    transition: background 0.15s ease, border-color 0.15s ease, box-shadow 0.15s ease, transform 0.1s ease;
}
.stApp button[kind="primary"]:hover,
.stApp button[kind="primaryFormSubmit"]:hover {
    background: var(--lv-primary-hover);
    border-color: var(--lv-primary-hover);
    color: #FFFFFF;
    box-shadow: 0 3px 10px rgba(126, 50, 66, 0.22);
}
.stApp button[kind="primary"]:active,
.stApp button[kind="primaryFormSubmit"]:active {
    background: var(--lv-primary-active);
    border-color: var(--lv-primary-active);
    transform: translateY(0.5px);
}

.stApp button[kind="secondary"],
.stApp button[kind="secondaryFormSubmit"] {
    background: var(--lv-card);
    border: 1px solid var(--lv-border-strong);
    color: var(--lv-text-body);
    font-size: 13.5px;
    font-weight: 550;
    line-height: 1.2;
    border-radius: 10px;
    padding: 9px 15px;
    min-height: 40px;
    box-shadow: 0 1px 2px rgba(40, 35, 38, 0.03);
    transition: background 0.15s ease, border-color 0.15s ease, color 0.15s ease, box-shadow 0.15s ease;
}
.stApp button[kind="secondary"]:hover,
.stApp button[kind="secondaryFormSubmit"]:hover {
    background: var(--lv-primary-soft);
    border-color: #DDBFC7;
    color: var(--lv-primary);
}
.stApp button[kind="secondary"]:active,
.stApp button[kind="secondaryFormSubmit"]:active {
    background: var(--lv-primary-soft-strong);
}

.stApp button[kind="tertiary"] {
    background: transparent;
    border: 1px solid transparent;
    color: var(--lv-text-body);
    font-size: 13.5px;
    font-weight: 550;
    line-height: 1.2;
    border-radius: 10px;
    padding: 9px 12px;
    min-height: 40px;
    box-shadow: none;
    transition: background 0.15s ease, color 0.15s ease, border-color 0.15s ease;
}
.stApp button[kind="tertiary"]:hover {
    background: var(--lv-surface);
    border-color: transparent;
    color: var(--lv-text-strong);
}

.stApp button:focus-visible {
    outline: 2px solid var(--lv-primary) !important;
    outline-offset: 2px !important;
    box-shadow: 0 0 0 4px rgba(150, 63, 80, 0.14) !important;
}
.stApp button:disabled,
.stApp button[disabled] {
    opacity: 0.5 !important;
    cursor: not-allowed !important;
    box-shadow: none !important;
    transform: none !important;
}

.stApp button > div {
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 7px;
}
.stApp button [data-has-shortcut] {
    display: inline-flex;
    align-items: center;
    gap: 7px;
}
.stApp button [data-testid="stIconMaterial"] { font-size: 18px; line-height: 1; }
.stApp button [data-testid="stMarkdownContainer"] p {
    margin: 0;
    font-size: inherit;
    font-weight: inherit;
    line-height: 1.2;
    color: inherit;
}

/* Compact buttons used inside cards, rows and toolbars */
.stApp [class*="st-key-rowbtn_"] button,
.stApp [class*="st-key-dangerbtn_"] button {
    min-height: 32px !important;
    height: 32px !important;
    padding: 0 11px !important;
    font-size: 12.5px !important;
    font-weight: 600 !important;
    border-radius: 8px !important;
    gap: 5px !important;
    box-shadow: none !important;
}
.stApp [class*="st-key-rowbtn_"] button > div,
.stApp [class*="st-key-dangerbtn_"] button > div { gap: 5px !important; }
.stApp [class*="st-key-rowbtn_"] button [data-has-shortcut],
.stApp [class*="st-key-dangerbtn_"] button [data-has-shortcut] { gap: 5px !important; }
.stApp [class*="st-key-rowbtn_"] button [data-testid="stIconMaterial"],
.stApp [class*="st-key-dangerbtn_"] button [data-testid="stIconMaterial"] { font-size: 16px !important; }

.stApp [class*="st-key-rowbtn_"] button[kind="secondary"] {
    background: var(--lv-card) !important;
    border-color: var(--lv-border-strong) !important;
    color: var(--lv-text-body) !important;
}
.stApp [class*="st-key-rowbtn_"] button[kind="secondary"]:hover {
    background: var(--lv-primary-soft) !important;
    border-color: #DDBFC7 !important;
    color: var(--lv-primary) !important;
}
.stApp [class*="st-key-rowbtn_"] button[kind="tertiary"] {
    background: transparent !important;
    border-color: transparent !important;
    color: var(--lv-text-medium) !important;
}
.stApp [class*="st-key-rowbtn_"] button[kind="tertiary"]:hover {
    background: var(--lv-surface) !important;
    color: var(--lv-text-strong) !important;
}

/* Destructive buttons */
.stApp [class*="st-key-rowbtn_delete_"] button[kind="secondary"],
.stApp [class*="st-key-rowbtn_delete_"] button[kind="tertiary"] {
    color: #9C3A32 !important;
}
.stApp [class*="st-key-rowbtn_delete_"] button[kind="secondary"]:hover,
.stApp [class*="st-key-rowbtn_delete_"] button[kind="tertiary"]:hover {
    background: var(--lv-danger-bg) !important;
    border-color: var(--lv-danger-border) !important;
    color: #8E332B !important;
}
.stApp [class*="st-key-dangerbtn_"] button {
    background: #B0453B !important;
    border: 1px solid #B0453B !important;
    color: #FFFFFF !important;
}
.stApp [class*="st-key-dangerbtn_"] button:hover {
    background: #98382F !important;
    border-color: #98382F !important;
    color: #FFFFFF !important;
}

/* ==================================================================
   9. Anchor buttons & empty states
   ================================================================== */
.lv-btn {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    gap: 7px;
    height: 40px;
    padding: 0 16px;
    border-radius: 10px;
    border: 1px solid transparent;
    font-size: 13.5px;
    font-weight: 600;
    line-height: 1.2;
    text-decoration: none !important;
    cursor: pointer;
    transition: background 0.15s ease, border-color 0.15s ease, color 0.15s ease;
}
.lv-btn--primary { background: var(--lv-primary); border-color: var(--lv-primary); color: #FFFFFF !important; }
.lv-btn--primary:hover { background: var(--lv-primary-hover); border-color: var(--lv-primary-hover); color: #FFFFFF !important; }
.lv-btn--secondary { background: var(--lv-card); border-color: var(--lv-border-strong); color: var(--lv-text-body) !important; }
.lv-btn--secondary:hover { background: var(--lv-primary-soft); border-color: #DDBFC7; color: var(--lv-primary) !important; }

.lv-empty {
    display: flex;
    flex-direction: column;
    align-items: center;
    text-align: center;
    padding: 18px 12px 10px 12px;
}
.lv-empty-icon {
    width: 46px;
    height: 46px;
    border-radius: 14px;
    background: var(--lv-primary-soft);
    color: var(--lv-primary);
    display: inline-flex;
    align-items: center;
    justify-content: center;
    margin-bottom: 12px;
}
.lv-empty-title {
    font-size: 15px;
    font-weight: 650;
    color: var(--lv-text-strong);
    line-height: 1.35;
    letter-spacing: -0.01em;
}
.lv-empty-text {
    font-size: 13px;
    line-height: 1.55;
    color: var(--lv-text-medium);
    max-width: 420px;
    margin: 5px 0 0 0;
}
.lv-empty-actions {
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 10px;
    margin-top: 14px;
}
[class*="st-key-empty_cta_"] {
    align-self: center !important;
}

/* ==================================================================
   10. Dashboard
   ================================================================== */
.lv-fact-grid {
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 10px;
    width: 100%;
}
/* Dashboard plan panel lives in a narrower card: use 2 columns by default
   and 3 only when the card itself is wide enough (container query). */
.lv-fact-grid--compact { grid-template-columns: repeat(2, minmax(0, 1fr)); }
.lv-fact-grid--compact .lv-fact { padding: 9px 10px; border-radius: 10px; }
.lv-fact-grid--compact .lv-fact-label { font-size: 10.5px; gap: 4px; }
.lv-fact-grid--compact .lv-fact-value { font-size: 14px; }
[class*="st-key-lv_card_plan"] { container-type: inline-size; }
[class*="st-key-lv_card_plan"] .lv-plan-progress-meta { font-size: 11px; gap: 2px 8px; flex-wrap: wrap; }
@container (min-width: 380px) {
    .lv-fact-grid--compact { grid-template-columns: repeat(3, minmax(0, 1fr)); }
}
/* Stack the plan and session panels when the dashboard content area is
   narrow (e.g. tablet width with the sidebar open) so neither card is
   squeezed into unreadable columns. Threshold = container width. */
[class*="st-key-lv_dash_cols"] { container-type: inline-size; }
@container (max-width: 660px) {
    [class*="st-key-lv_dash_cols"] [data-testid="stHorizontalBlock"] {
        flex-wrap: wrap !important;
        row-gap: 16px !important;
    }
    [class*="st-key-lv_dash_cols"] [data-testid="stColumn"] {
        flex: 1 1 100% !important;
        width: 100% !important;
        min-width: 100% !important;
        max-width: 100% !important;
    }
}
.lv-fact {
    background: var(--lv-soft);
    border: 1px solid var(--lv-border-light);
    border-radius: 12px;
    padding: 11px 12px;
    min-width: 0;
}
.lv-fact-label {
    display: flex;
    align-items: center;
    gap: 5px;
    font-size: 11px;
    font-weight: 600;
    letter-spacing: 0.01em;
    color: var(--lv-text-medium);
    line-height: 1.3;
}
.lv-fact-label .lv-icon { color: var(--lv-primary); opacity: 0.85; }
.lv-fact-value {
    font-size: 16px;
    font-weight: 680;
    letter-spacing: -0.015em;
    color: var(--lv-text-strong);
    line-height: 1.3;
    margin-top: 4px;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
}

.lv-plan-progress {
    background: var(--lv-soft);
    border: 1px solid var(--lv-border-light);
    border-radius: 12px;
    padding: 13px 14px 12px 14px;
}
.lv-plan-progress-head {
    display: flex;
    align-items: baseline;
    justify-content: space-between;
    gap: 10px;
    margin-bottom: 9px;
}
.lv-plan-progress-label { font-size: 12.5px; font-weight: 600; color: var(--lv-text-body); }
.lv-plan-progress-pct {
    font-size: 16px;
    font-weight: 700;
    letter-spacing: -0.02em;
    color: var(--lv-primary);
    font-variant-numeric: tabular-nums;
}
.lv-plan-progress-meta {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
    margin-top: 9px;
    font-size: 12px;
    color: var(--lv-text-medium);
}
.lv-plan-progress-meta b { color: var(--lv-text-body); font-weight: 650; }

.lv-progress {
    height: 8px;
    width: 100%;
    border-radius: 999px;
    background: #EBE1E2;
    overflow: hidden;
}
.lv-progress > span {
    display: block;
    height: 100%;
    border-radius: 999px;
    background: linear-gradient(90deg, var(--lv-primary) 0%, #B05A6B 100%);
}

/* Upcoming sessions */
.lv-session-list { display: flex; flex-direction: column; gap: 8px; }
.lv-session-item {
    display: flex;
    align-items: center;
    gap: 11px;
    padding: 10px 11px;
    background: var(--lv-soft);
    border: 1px solid var(--lv-border-light);
    border-radius: 12px;
}
.lv-session-date {
    width: 40px;
    height: 44px;
    flex: 0 0 auto;
    border-radius: 10px;
    background: var(--lv-card);
    border: 1px solid var(--lv-border);
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    line-height: 1;
}
.lv-session-day {
    font-size: 15px;
    font-weight: 700;
    color: var(--lv-primary);
    letter-spacing: -0.02em;
}
.lv-session-month {
    font-size: 9.5px;
    font-weight: 650;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: var(--lv-text-medium);
    margin-top: 3px;
}
.lv-session-body { flex: 1 1 auto; min-width: 0; }
.lv-session-topic {
    font-size: 13.5px;
    font-weight: 620;
    color: var(--lv-text-strong);
    line-height: 1.35;
    overflow-wrap: anywhere;
    display: -webkit-box;
    -webkit-line-clamp: 2;
    -webkit-box-orient: vertical;
    overflow: hidden;
}
.lv-session-meta {
    display: flex;
    align-items: center;
    gap: 5px;
    flex-wrap: wrap;
    font-size: 11.5px;
    color: var(--lv-text-medium);
    margin-top: 3px;
    line-height: 1.3;
}
.lv-session-meta .lv-icon { opacity: 0.8; }
.lv-session-side {
    flex: 0 0 auto;
    display: flex;
    flex-direction: column;
    align-items: flex-end;
    gap: 4px;
}
.lv-session-foot {
    font-size: 11.5px;
    color: var(--lv-text-muted);
    padding: 2px 2px 0 2px;
}

/* Quiz activity rows */
[class*="st-key-lv_quiz_row_"],
[class*="st-key-lv_attempt_row_"] {
    background: var(--lv-soft) !important;
    border: 1px solid var(--lv-border-light) !important;
    border-radius: 12px !important;
    padding: 9px 12px 9px 14px !important;
    gap: 10px !important;
    width: 100% !important;
    transition: border-color 0.15s ease, background 0.15s ease;
}
[class*="st-key-lv_quiz_row_"]:hover,
[class*="st-key-lv_attempt_row_"]:hover {
    border-color: #DFCFD3 !important;
    background: #FBF9F9 !important;
}
[class*="st-key-lv_quiz_row_"] > [data-testid="stElementContainer"]:first-child,
[class*="st-key-lv_attempt_row_"] > [data-testid="stElementContainer"]:first-child {
    flex: 1 1 auto !important;
    width: auto !important;
    min-width: 0 !important;
}
[class*="st-key-lv_quiz_row_"] > [data-testid="stElementContainer"]:last-child,
[class*="st-key-lv_attempt_row_"] > [data-testid="stElementContainer"]:last-child {
    flex: 0 0 auto !important;
}
[class*="st-key-lv_quiz_row_"] [data-testid="stMarkdownContainer"] > div { width: 100%; }

.lv-quiz-row {
    display: grid;
    grid-template-columns: minmax(0, 1fr) auto auto;
    align-items: center;
    column-gap: 20px;
    width: 100%;
}
.lv-quiz-main { min-width: 0; }
.lv-quiz-title {
    font-size: 13.5px;
    font-weight: 620;
    color: var(--lv-text-strong);
    line-height: 1.35;
    overflow-wrap: anywhere;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
}
.lv-quiz-meta {
    font-size: 11.5px;
    color: var(--lv-text-medium);
    line-height: 1.35;
    margin-top: 3px;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
}
.lv-quiz-score, .lv-quiz-frac {
    display: flex;
    flex-direction: column;
    align-items: flex-end;
    line-height: 1.15;
    min-width: 46px;
}
.lv-quiz-score-val {
    font-size: 16px;
    font-weight: 700;
    letter-spacing: -0.02em;
    font-variant-numeric: tabular-nums;
}
.lv-quiz-score-lbl {
    font-size: 10.5px;
    font-weight: 550;
    color: var(--lv-text-muted);
    margin-top: 3px;
}
.lv-quiz-score--good .lv-quiz-score-val { color: #23664A; }
.lv-quiz-score--mid .lv-quiz-score-val { color: #946A17; }
.lv-quiz-score--low .lv-quiz-score-val { color: #A23E35; }
.lv-quiz-frac-val { font-size: 13px; font-weight: 600; color: var(--lv-text-body); font-variant-numeric: tabular-nums; }
.lv-expander-meta {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 4px 18px;
    font-size: 12.5px;
    line-height: 1.5;
    color: var(--lv-text-medium);
    margin: 0 0 10px 0;
}
.lv-expander-meta strong {
    color: var(--lv-text-strong);
    font-weight: 620;
}

/* ==================================================================
   11. Documents
   ================================================================== */
.lv-upload-head {
    display: flex;
    align-items: flex-start;
    gap: 14px;
    scroll-margin-top: 24px;
}
.lv-upload-icon {
    width: 46px;
    height: 46px;
    flex: 0 0 auto;
    border-radius: 14px;
    background: var(--lv-primary-soft);
    color: var(--lv-primary);
    display: inline-flex;
    align-items: center;
    justify-content: center;
    transition: box-shadow 0.2s ease;
}
.lv-upload-head:target .lv-upload-icon {
    box-shadow: 0 0 0 4px rgba(150, 63, 80, 0.18);
}
.lv-upload-copy { min-width: 0; }
.lv-upload-title {
    font-size: 17px;
    font-weight: 660;
    letter-spacing: -0.015em;
    line-height: 1.3;
    color: var(--lv-text-strong);
    margin: 0;
}
.lv-upload-sub {
    font-size: 13.5px;
    line-height: 1.55;
    color: var(--lv-text-medium);
    margin: 4px 0 0 0;
    max-width: 640px;
}
.lv-upload-tags {
    display: flex;
    align-items: center;
    flex-wrap: wrap;
    gap: 6px;
    margin-top: 10px;
}
.lv-tag {
    display: inline-flex;
    align-items: center;
    padding: 2px 8px;
    border-radius: 6px;
    background: var(--lv-primary-soft);
    border: 1px solid #E9D6DA;
    color: var(--lv-primary-hover);
    font-size: 10.5px;
    font-weight: 650;
    letter-spacing: 0.05em;
    line-height: 1.5;
}
.lv-tag--muted {
    background: var(--lv-soft);
    border-color: var(--lv-border);
    color: var(--lv-text-medium);
    letter-spacing: 0.005em;
    font-weight: 550;
    font-size: 11px;
}

/* Library toolbar strip */
[class*="st-key-lv_toolbar_"] {
    background: var(--lv-soft) !important;
    border: 1px solid var(--lv-border) !important;
    border-radius: 14px !important;
    padding: 11px 13px 11px 18px !important;
    gap: 8px !important;
    align-items: center !important;
    width: 100% !important;
}
[class*="st-key-lv_toolbar_"] > [data-testid="stElementContainer"]:first-child {
    flex: 1 1 auto !important;
    width: auto !important;
    min-width: 0 !important;
}
[class*="st-key-lv_toolbar_"] > [data-testid="stElementContainer"]:not(:first-child) {
    flex: 0 0 auto !important;
}
.lv-toolbar-title {
    font-size: 13.5px;
    font-weight: 650;
    color: var(--lv-text-strong);
    line-height: 1.3;
}
.lv-toolbar-sub {
    font-size: 12px;
    color: var(--lv-text-medium);
    line-height: 1.35;
    margin-top: 2px;
}

/* Empty library card */
.st-key-lv_card_docs_empty {
    border-style: dashed !important;
    border-color: var(--lv-border-strong) !important;
    background: var(--lv-card) !important;
    padding: 30px 20px !important;
}

/* Document cards */
[class*="st-key-lv_card_doc_"] { gap: 11px !important; }

.lv-doc-top {
    display: flex;
    align-items: flex-start;
    gap: 12px;
    width: 100%;
}
.lv-doc-icon {
    width: 42px;
    height: 42px;
    flex: 0 0 auto;
    border-radius: 11px;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    border: 1px solid transparent;
}
.lv-doc-icon--pdf { background: #F8E7EB; color: var(--lv-primary); border-color: #EFD5DB; }
.lv-doc-icon--docx { background: #F1ECE7; color: #6B5847; border-color: #E5DCD3; }
.lv-doc-icon--txt { background: #EFEDEA; color: #5C5550; border-color: #E3DEDA; }
.lv-doc-main { flex: 1 1 auto; min-width: 0; }
.lv-doc-name {
    font-size: 14.5px;
    font-weight: 650;
    line-height: 1.35;
    letter-spacing: -0.008em;
    color: var(--lv-text-strong);
    overflow-wrap: anywhere;
    word-break: break-word;
}
.lv-doc-meta {
    display: flex;
    align-items: center;
    flex-wrap: wrap;
    gap: 6px;
    margin-top: 5px;
    font-size: 12px;
    color: var(--lv-text-medium);
    line-height: 1.4;
}
.lv-filetype {
    display: inline-flex;
    align-items: center;
    padding: 1px 6px;
    border-radius: 5px;
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 0.06em;
    line-height: 1.5;
    border: 1px solid transparent;
}
.lv-filetype--pdf { background: #F8E7EB; color: var(--lv-primary); border-color: #EFD5DB; }
.lv-filetype--docx { background: #F1ECE7; color: #6B5847; border-color: #E5DCD3; }
.lv-filetype--txt { background: #EFEDEA; color: #5C5550; border-color: #E3DEDA; }
.lv-dot { color: var(--lv-text-subtle); }
.lv-inline-meta { display: inline-flex; align-items: center; gap: 4px; }
.lv-doc-status {
    flex: 0 0 auto;
    display: flex;
    align-items: center;
    gap: 6px 10px;
    flex-wrap: wrap;
    padding-top: 2px;
}
.lv-doc-status-pair { display: inline-flex; align-items: center; gap: 5px; }
.lv-status-key {
    font-size: 10.5px;
    font-weight: 620;
    letter-spacing: 0.05em;
    text-transform: uppercase;
    color: var(--lv-text-muted);
}
.lv-doc-stats {
    display: flex;
    align-items: center;
    flex-wrap: wrap;
    gap: 6px 14px;
    padding: 9px 12px;
    background: var(--lv-soft);
    border: 1px solid var(--lv-border-light);
    border-radius: 10px;
    font-size: 12px;
    color: var(--lv-text-medium);
    line-height: 1.4;
}
.lv-doc-stats b { color: var(--lv-text-body); font-weight: 650; font-variant-numeric: tabular-nums; }

/* Delete confirmation */
.lv-confirm {
    display: flex;
    align-items: flex-start;
    gap: 10px;
    padding: 11px 12px;
    background: var(--lv-danger-bg);
    border: 1px solid var(--lv-danger-border);
    border-radius: 12px;
}
.lv-confirm-icon {
    width: 28px;
    height: 28px;
    border-radius: 8px;
    flex: 0 0 auto;
    background: rgba(181, 71, 62, 0.12);
    color: #9C3A32;
    display: inline-flex;
    align-items: center;
    justify-content: center;
}
.lv-confirm-body { min-width: 0; }
.lv-confirm-title { font-size: 13px; font-weight: 650; color: #7F2E27; line-height: 1.4; overflow-wrap: anywhere; }
.lv-confirm-text { font-size: 12.5px; line-height: 1.5; color: #8E332B; margin-top: 2px; }

.st-key-docs_delete_actions { gap: 8px !important; }

/* Chunks panel */
[class*="st-key-lv_chunks_"] {
    background: var(--lv-soft) !important;
    border: 1px solid var(--lv-border-light) !important;
    border-radius: 12px !important;
    padding: 13px 14px !important;
    gap: 9px !important;
    width: 100% !important;
}
.lv-chunks-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
    flex-wrap: wrap;
}
.lv-chunks-title { font-size: 13px; font-weight: 650; color: var(--lv-text-strong); }
.lv-chunks-meta { font-size: 11.5px; color: var(--lv-text-medium); }
.lv-chunk {
    background: var(--lv-card);
    border: 1px solid var(--lv-border-light);
    border-radius: 10px;
    padding: 10px 12px;
}
.lv-chunk-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
    flex-wrap: wrap;
    margin-bottom: 5px;
}
.lv-chunk-index {
    font-size: 11px;
    font-weight: 650;
    letter-spacing: 0.04em;
    text-transform: uppercase;
    color: var(--lv-primary);
}
.lv-chunk-loc { font-size: 11.5px; color: var(--lv-text-muted); }
.lv-chunk-text {
    font-size: 13px;
    line-height: 1.6;
    color: var(--lv-text-body);
    overflow-wrap: anywhere;
    white-space: pre-line;
}
.lv-page-info {
    font-size: 12px;
    font-weight: 550;
    color: var(--lv-text-medium);
    padding: 0 4px;
    white-space: nowrap;
}
[class*="st-key-lv_chunks_"] [data-testid="stHorizontalBlock"] { justify-content: center; align-items: center; }

/* ==================================================================
   12. Legacy page components
   ================================================================== */
/* Citations (AI chat sources) */
.lv-citation {
    background: var(--lv-soft);
    border: 1px solid var(--lv-border-light);
    border-radius: 12px;
    padding: 12px 14px;
    margin-bottom: 8px;
}
.lv-citation-head { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.lv-citation-label {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    min-width: 26px;
    height: 22px;
    padding: 0 7px;
    border-radius: 6px;
    background: var(--lv-primary-soft);
    color: var(--lv-primary);
    font-size: 11px;
    font-weight: 700;
}
.lv-citation-file { font-size: 13px; font-weight: 620; color: var(--lv-text-strong); overflow-wrap: anywhere; }
.lv-citation-meta { font-size: 11.5px; color: var(--lv-text-medium); margin-top: 3px; }
.lv-citation-excerpt {
    font-size: 12.5px;
    line-height: 1.55;
    color: var(--lv-text-body);
    margin: 7px 0 0 0;
    padding-left: 10px;
    border-left: 2px solid var(--lv-border-strong);
    overflow-wrap: anywhere;
}

/* Agent activity */
.lv-activity {
    display: flex;
    align-items: flex-start;
    gap: 10px;
    padding: 10px 12px;
    background: var(--lv-card);
    border: 1px solid var(--lv-border-light);
    border-radius: 12px;
    margin-bottom: 8px;
}
.lv-activity-icon {
    width: 28px;
    height: 28px;
    border-radius: 8px;
    flex: 0 0 auto;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    background: var(--lv-success-bg);
    color: #23664A;
}
.lv-activity--error .lv-activity-icon { background: var(--lv-danger-bg); color: #9C3A32; }
.lv-activity-body { flex: 1 1 auto; min-width: 0; }
.lv-activity-head { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.lv-activity-tool { font-size: 12.5px; font-weight: 650; color: var(--lv-text-strong); }
.lv-activity-summary { font-size: 12.5px; line-height: 1.5; color: var(--lv-text-medium); margin-top: 2px; overflow-wrap: anywhere; }
.lv-activity-error { font-size: 12px; color: #8E332B; margin-top: 3px; overflow-wrap: anywhere; }

/* Chat welcome */
.lv-chat-welcome {
    display: flex;
    flex-direction: column;
    align-items: center;
    text-align: center;
    padding: 26px 16px 18px 16px;
}
.lv-chat-welcome-icon {
    width: 64px;
    height: 64px;
    border-radius: 20px;
    background: var(--lv-primary-soft);
    color: var(--lv-primary);
    display: inline-flex;
    align-items: center;
    justify-content: center;
    margin-bottom: 16px;
    box-shadow: 0 0 0 6px rgba(240, 226, 229, 0.45);
}
.lv-chat-welcome-title {
    font-size: 22px;
    font-weight: 680;
    letter-spacing: -0.02em;
    color: var(--lv-text-strong);
    line-height: 1.25;
}
.lv-chat-welcome-desc {
    font-size: 14px;
    line-height: 1.6;
    color: var(--lv-text-medium);
    max-width: 480px;
    margin: 8px 0 0 0;
}
.lv-suggest-label {
    font-size: 10.5px;
    font-weight: 650;
    letter-spacing: 0.1em;
    text-transform: uppercase;
    color: var(--lv-text-muted);
    margin: 4px 0 2px 2px;
}
[class*="st-key-suggest_"] button {
    justify-content: flex-start !important;
    height: auto !important;
    min-height: 52px !important;
    padding: 12px 14px !important;
    background: var(--lv-card) !important;
    border: 1px solid var(--lv-border) !important;
    color: var(--lv-text-body) !important;
    box-shadow: 0 1px 2px rgba(40, 35, 38, 0.03) !important;
    white-space: normal !important;
}
[class*="st-key-suggest_"] button:hover {
    background: var(--lv-primary-soft) !important;
    border-color: #DDBFC7 !important;
    color: var(--lv-primary) !important;
}
[class*="st-key-suggest_"] button > div { width: 100%; justify-content: flex-start !important; }
[class*="st-key-suggest_"] button [data-has-shortcut] { justify-content: flex-start !important; text-align: left; gap: 10px !important; }
[class*="st-key-suggest_"] button [data-testid="stMarkdownContainer"] { text-align: left; }
[class*="st-key-suggest_"] button [data-testid="stMarkdownContainer"] p { font-size: 13px; line-height: 1.4; white-space: normal; }
[class*="st-key-suggest_"] button [data-testid="stIconMaterial"] { color: var(--lv-primary); }

/* Quiz question & review */
.lv-question-head { display: flex; align-items: center; justify-content: space-between; gap: 10px; flex-wrap: wrap; }
.lv-question-label {
    font-size: 11px;
    font-weight: 650;
    letter-spacing: 0.09em;
    text-transform: uppercase;
    color: var(--lv-primary);
}
.lv-question-text {
    font-size: 14.5px;
    font-weight: 560;
    line-height: 1.55;
    color: var(--lv-text-strong);
    margin: 6px 0 0 0;
    overflow-wrap: anywhere;
}

.lv-review-card {
    background: var(--lv-card);
    border: 1px solid var(--lv-border);
    border-left: 3px solid var(--lv-border-strong);
    border-radius: 12px;
    padding: 13px 15px;
    margin-bottom: 10px;
    box-shadow: 0 1px 2px rgba(40, 35, 38, 0.03);
}
.lv-review-card--correct { border-left-color: #3E8E6B; }
.lv-review-card--incorrect { border-left-color: #C05A50; }
.lv-review-head { display: flex; align-items: center; justify-content: space-between; gap: 10px; flex-wrap: wrap; }
.lv-review-number { font-size: 13px; font-weight: 650; color: var(--lv-text-strong); }
.lv-review-answers { display: flex; flex-wrap: wrap; gap: 6px 18px; margin-top: 8px; }
.lv-review-answer { font-size: 12.5px; color: var(--lv-text-medium); }
.lv-review-answer b { color: var(--lv-text-strong); font-weight: 650; }
.lv-review-explanation {
    font-size: 12.5px;
    line-height: 1.55;
    color: var(--lv-text-body);
    margin-top: 8px;
    padding: 8px 10px;
    background: var(--lv-soft);
    border-radius: 8px;
    overflow-wrap: anywhere;
}
.lv-review-sources { font-size: 11.5px; color: var(--lv-text-muted); margin-top: 6px; overflow-wrap: anywhere; }

/* Progress rows */
.lv-topic-row {
    display: flex;
    align-items: center;
    gap: 14px;
    padding: 12px 14px;
    background: var(--lv-card);
    border: 1px solid var(--lv-border);
    border-radius: 12px;
    margin-bottom: 8px;
    box-shadow: 0 1px 2px rgba(40, 35, 38, 0.03);
}
.lv-topic-main { flex: 1 1 auto; min-width: 0; }
.lv-topic-name { font-size: 13.5px; font-weight: 620; color: var(--lv-text-strong); line-height: 1.35; overflow-wrap: anywhere; }
.lv-topic-meta { font-size: 11.5px; color: var(--lv-text-medium); margin-top: 3px; }
.lv-topic-side { flex: 0 0 auto; display: flex; align-items: center; gap: 10px; }
.lv-topic-score { font-size: 13px; font-weight: 700; color: var(--lv-text-strong); font-variant-numeric: tabular-nums; min-width: 48px; text-align: right; }

.lv-weak-card {
    background: var(--lv-card);
    border: 1px solid var(--lv-border);
    border-left: 3px solid #C05A50;
    border-radius: 12px;
    padding: 12px 14px;
    margin-bottom: 8px;
}
.lv-weak-head { display: flex; align-items: center; justify-content: space-between; gap: 10px; flex-wrap: wrap; }
.lv-weak-title { font-size: 13.5px; font-weight: 620; color: var(--lv-text-strong); }
.lv-weak-meta { font-size: 12px; color: var(--lv-text-medium); margin-top: 4px; }

/* Plan overview (Study Planner) */
.lv-overview-grid {
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: 10px;
    width: 100%;
}

/* Brand mark */
.lv-brand-mark {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    flex: 0 0 auto;
    line-height: 0;
}
.lv-brand-svg { display: block; border-radius: 11px; }

/* Empty state used inline inside a keyed card (HTML only) */
.lv-empty--inline { padding: 10px 8px 6px 8px; }

/* Chat message cards (custom chat history) */
.chat-wrapper { display: flex; flex-direction: column; gap: 2px; }
.lv-msg {
    display: flex;
    align-items: flex-start;
    gap: 10px;
    margin-bottom: 10px;
    width: 100%;
}
.lv-msg--user { flex-direction: row-reverse; }
.lv-msg-avatar {
    width: 32px;
    height: 32px;
    flex: 0 0 auto;
    border-radius: 10px;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    background: var(--lv-primary-soft);
    color: var(--lv-primary);
    margin-top: 2px;
}
.lv-msg--user .lv-msg-avatar { background: var(--lv-surface); color: var(--lv-text-body); }
.lv-msg-content { display: flex; flex-direction: column; gap: 4px; min-width: 0; max-width: 82%; }
.lv-msg--user .lv-msg-content { align-items: flex-end; }
.lv-msg-label { font-size: 11px; font-weight: 650; letter-spacing: 0.03em; color: var(--lv-text-muted); padding: 0 3px; }
.lv-msg-bubble {
    padding: 11px 14px;
    border-radius: 14px;
    border: 1px solid var(--lv-border);
    background: var(--lv-card);
    color: var(--lv-text-body);
    font-size: 14px;
    line-height: 1.6;
    overflow-wrap: anywhere;
    white-space: pre-wrap;
    box-shadow: 0 1px 2px rgba(40, 35, 38, 0.03);
}
.lv-msg--user .lv-msg-bubble {
    background: var(--lv-primary-soft);
    border-color: #E6D1D6;
    color: var(--lv-text-strong);
    border-top-right-radius: 5px;
}
.lv-msg--assistant .lv-msg-bubble { border-top-left-radius: 5px; }

/* Quiz question cards */
[class*="st-key-lv_quiz_q_"] {
    background: var(--lv-card) !important;
    border: 1px solid var(--lv-border) !important;
    border-radius: var(--lv-radius-lg) !important;
    padding: 18px 18px 16px 18px !important;
    gap: 10px !important;
    box-shadow: var(--lv-shadow-card);
}
.lv-question-top {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
    flex-wrap: wrap;
}
.lv-question-topic {
    font-size: 11px;
    font-weight: 600;
    color: var(--lv-text-medium);
    padding: 2px 8px;
    border-radius: 999px;
    background: var(--lv-soft);
    border: 1px solid var(--lv-border-light);
}

/* Planner session cards (inside timetable expanders) */
[class*="st-key-lv_session_card_"] {
    background: var(--lv-soft) !important;
    border: 1px solid var(--lv-border-light) !important;
    border-radius: 12px !important;
    padding: 13px 14px !important;
    gap: 8px !important;
}
.lv-planner-session-head { display: flex; align-items: flex-start; justify-content: space-between; gap: 10px; }
.lv-planner-session-topic {
    font-size: 13.5px;
    font-weight: 640;
    color: var(--lv-text-strong);
    line-height: 1.4;
    overflow-wrap: anywhere;
}
.lv-planner-session-meta {
    font-size: 11.5px;
    color: var(--lv-text-medium);
    margin-top: 3px;
    line-height: 1.45;
    overflow-wrap: anywhere;
}
.lv-planner-session-foot { font-size: 11.5px; color: var(--lv-text-muted); margin-top: 2px; }

/* Document action rows, delete confirmation and chunk pagination */
[class*="st-key-lv_doc_actions_"] { gap: 8px !important; width: 100% !important; }
[class*="st-key-lv_doc_actions_"] > [data-testid="stElementContainer"] { flex: 0 0 auto !important; width: auto !important; }
[class*="st-key-docs_delete_actions_"] { gap: 8px !important; width: 100% !important; }
[class*="st-key-lv_chunk_pager_"] {
    justify-content: center !important;
    align-items: center !important;
    gap: 10px !important;
    width: 100% !important;
}
[class*="st-key-lv_chunk_pager_"] > [data-testid="stElementContainer"] { flex: 0 0 auto !important; width: auto !important; }

/* Library toolbar buttons keep a comfortable tap target */
[class*="st-key-lv_toolbar_"] button { min-height: 38px !important; height: 38px !important; padding: 0 13px !important; font-size: 13px !important; }

/* Study planner / practice form cards use the same keyed-card treatment */
[class*="st-key-lv_card_"] input, [class*="st-key-lv_card_"] textarea { font-size: 14px; }

/* Simple activity rows used by recent_activity_card */
.lv-activity-row {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
    padding: 10px 12px;
    background: var(--lv-soft);
    border: 1px solid var(--lv-border-light);
    border-radius: 12px;
    margin-bottom: 8px;
}
.lv-activity-row:last-child { margin-bottom: 0; }
.lv-activity-row-main { min-width: 0; }
.lv-activity-row-title {
    font-size: 13.5px;
    font-weight: 620;
    color: var(--lv-text-strong);
    line-height: 1.35;
    overflow-wrap: anywhere;
}
.lv-activity-row-meta { font-size: 11.5px; color: var(--lv-text-medium); margin-top: 2px; }
.lv-activity-row-score {
    font-size: 15px;
    font-weight: 700;
    font-variant-numeric: tabular-nums;
    flex: 0 0 auto;
}
.lv-activity-row-score--good { color: #23664A; }
.lv-activity-row-score--mid { color: #8A6416; }
.lv-activity-row-score--low { color: #A23E35; }

/* ==================================================================
   13. Streamlit widgets
   ================================================================== */
/* Alerts */
[data-testid="stAlert"] { margin: 0; }
[data-testid="stAlertContainer"] {
    border-radius: 12px;
    padding: 11px 14px;
    border: 1px solid var(--lv-border);
    background: var(--lv-soft);
    color: var(--lv-text-body);
    box-shadow: none;
    align-items: flex-start;
}
[data-testid="stAlertContainer"] p { margin: 0; font-size: 13px !important; line-height: 1.5 !important; color: inherit; }
[data-testid="stAlertContainer"] [data-testid="stMarkdownContainer"] { color: inherit; }
[data-testid="stAlert"]:has([data-testid="stAlertContentSuccess"]) [data-testid="stAlertContainer"] {
    background: var(--lv-success-bg);
    border-color: var(--lv-success-border);
    color: var(--lv-success-text);
}
[data-testid="stAlert"]:has([data-testid="stAlertContentError"]) [data-testid="stAlertContainer"] {
    background: var(--lv-danger-bg);
    border-color: var(--lv-danger-border);
    color: #8E332B;
}
[data-testid="stAlert"]:has([data-testid="stAlertContentWarning"]) [data-testid="stAlertContainer"] {
    background: var(--lv-warning-bg);
    border-color: var(--lv-warning-border);
    color: var(--lv-warning-text);
}
[data-testid="stAlert"]:has([data-testid="stAlertContentInfo"]) [data-testid="stAlertContainer"] {
    background: var(--lv-info-bg);
    border-color: var(--lv-info-border);
    color: var(--lv-info-text);
}
[data-testid="stAlertContentSuccess"] > div,
[data-testid="stAlertContentError"] > div,
[data-testid="stAlertContentWarning"] > div,
[data-testid="stAlertContentInfo"] > div { align-items: flex-start; }

/* Progress bar */
[data-testid="stProgress"] { margin: 0; }
[data-testid="stProgressBarTrack"] {
    height: 9px !important;
    border-radius: 999px !important;
    background: #EBE1E2 !important;
    overflow: hidden;
}
[data-testid="stProgressBarTrack"] > div {
    background: linear-gradient(90deg, var(--lv-primary) 0%, #B05A6B 100%) !important;
    border-radius: 999px !important;
    height: 100%;
}

/* Inputs */
[data-testid="stWidgetLabel"] p {
    font-size: 12.5px !important;
    font-weight: 600 !important;
    color: var(--lv-text-body) !important;
    margin: 0 0 2px 0 !important;
}
[data-testid="stTextInputRootElement"],
[data-testid="stNumberInputContainer"],
[data-testid="stDateInputField"],
[data-testid="stSelectbox"] [role="group"] {
    background: var(--lv-card) !important;
    border: 1px solid var(--lv-border-strong) !important;
    border-radius: 10px !important;
    min-height: 42px;
    box-shadow: none !important;
    transition: border-color 0.15s ease, box-shadow 0.15s ease;
}
[data-testid="stTextInputRootElement"]:focus-within,
[data-testid="stNumberInputContainer"]:focus-within,
[data-testid="stDateInputField"]:focus-within,
[data-testid="stSelectbox"] [role="group"]:focus-within {
    border-color: var(--lv-primary) !important;
    box-shadow: 0 0 0 3px rgba(150, 63, 80, 0.13) !important;
}
[data-testid="stTextInputField"],
[data-testid="stNumberInputField"],
[data-testid="stDateInputField"] input,
[data-testid="stSelectbox"] input {
    color: var(--lv-text) !important;
    font-size: 14px !important;
    background: transparent !important;
}
[data-testid="stTextInputField"]::placeholder,
[data-testid="stNumberInputField"]::placeholder,
[data-testid="stSelectbox"] input::placeholder,
textarea::placeholder {
    color: var(--lv-text-subtle) !important;
    opacity: 1;
}
[data-testid="stNumberInputStepDown"],
[data-testid="stNumberInputStepUp"] { color: var(--lv-text-medium) !important; }
[data-testid="stNumberInputStepDown"]:hover,
[data-testid="stNumberInputStepUp"]:hover { background: var(--lv-primary-soft) !important; color: var(--lv-primary) !important; }
[data-testid="stDateInputField"] [role="spinbutton"] { color: var(--lv-text) !important; font-size: 13.5px; }
[data-testid="stDateInputField"] [role="spinbutton"][data-placeholder="true"] { color: var(--lv-text-subtle) !important; }
[data-testid="stDateInputCalendarButton"] { color: var(--lv-text-medium) !important; }
[data-testid="stSelectbox"] [role="group"] button { color: var(--lv-text-medium) !important; background: transparent !important; }

[role="listbox"] {
    background: var(--lv-card) !important;
    border: 1px solid var(--lv-border) !important;
    border-radius: 12px !important;
    box-shadow: 0 16px 40px rgba(40, 35, 38, 0.14) !important;
    padding: 5px !important;
}
[role="option"] {
    border-radius: 8px !important;
    font-size: 13.5px !important;
    color: var(--lv-text-body) !important;
    padding: 8px 10px !important;
}
[role="option"]:hover, [role="option"][data-focused="true"], [role="option"][aria-selected="true"] {
    background: var(--lv-primary-soft) !important;
    color: var(--lv-text-strong) !important;
}

/* Radio groups become answer-option tiles */
[data-testid="stRadio"] > label[data-testid="stWidgetLabel"] { display: none; }
[data-testid="stRadioGroup"] {
    display: flex !important;
    flex-direction: column !important;
    gap: 8px !important;
    width: 100% !important;
}
[data-testid="stRadioGroup"] > div { width: 100% !important; }
[data-testid="stRadioOption"] {
    display: flex !important;
    align-items: center !important;
    width: 100% !important;
    margin: 0 !important;
    padding: 10px 13px !important;
    border: 1px solid var(--lv-border) !important;
    border-radius: 10px !important;
    background: var(--lv-card) !important;
    cursor: pointer;
    transition: border-color 0.15s ease, background 0.15s ease;
}
[data-testid="stRadioOption"]:hover { border-color: var(--lv-border-strong) !important; background: var(--lv-soft) !important; }
[data-testid="stRadioOption"][data-selected="true"] {
    border-color: var(--lv-primary) !important;
    background: var(--lv-primary-soft) !important;
}
[data-testid="stRadioOption"] > div {
    display: flex !important;
    align-items: center !important;
    gap: 10px !important;
    width: 100% !important;
}
[data-testid="stRadioOption"] > div > div:first-child {
    width: 18px !important;
    height: 18px !important;
    min-width: 18px !important;
    border-radius: 50% !important;
    border: 1.5px solid var(--lv-border-strong) !important;
    background: var(--lv-card) !important;
    display: inline-flex !important;
    align-items: center !important;
    justify-content: center !important;
    flex: 0 0 auto;
}
[data-testid="stRadioOption"][data-selected="true"] > div > div:first-child {
    border-color: var(--lv-primary) !important;
    background: var(--lv-primary) !important;
}
[data-testid="stRadioOption"] > div > div:first-child > div {
    width: 6px !important;
    height: 6px !important;
    border-radius: 50% !important;
    background: transparent !important;
}
[data-testid="stRadioOption"][data-selected="true"] > div > div:first-child > div { background: #FFFFFF !important; }
[data-testid="stRadioOption"] [data-testid="stMarkdownContainer"] p {
    margin: 0 !important;
    font-size: 14px !important;
    line-height: 1.45 !important;
    font-weight: 500 !important;
    color: var(--lv-text-body) !important;
    white-space: normal;
    overflow-wrap: anywhere;
}
[data-testid="stRadioOption"][data-selected="true"] [data-testid="stMarkdownContainer"] p {
    color: var(--lv-primary-hover) !important;
    font-weight: 600 !important;
}

/* Forms */
[data-testid="stForm"] {
    border: none !important;
    padding: 0 !important;
    background: transparent !important;
    gap: 0.85rem;
}
[data-testid="stForm"] [data-testid="stVerticalBlock"] { gap: 0.85rem; }
[data-testid="stFormSubmitButton"] button { min-width: 160px; }

/* Expanders */
[data-testid="stExpander"] {
    background: var(--lv-card);
    border: 1px solid var(--lv-border) !important;
    border-radius: 12px !important;
    box-shadow: 0 1px 2px rgba(40, 35, 38, 0.03);
    overflow: hidden;
}
[data-testid="stExpander"] details { border: none !important; background: transparent !important; }
[data-testid="stExpander"] summary {
    background: var(--lv-card) !important;
    padding: 12px 14px !important;
    border-radius: 12px !important;
    color: var(--lv-text-body) !important;
    transition: background 0.15s ease;
}
[data-testid="stExpander"] summary:hover { background: var(--lv-soft) !important; }
[data-testid="stExpander"] summary p {
    font-size: 13.5px !important;
    font-weight: 600 !important;
    color: var(--lv-text-body) !important;
    margin: 0 !important;
}
[data-testid="stExpander"] summary [data-testid="stIconMaterial"] { color: var(--lv-text-medium) !important; }
[data-testid="stExpanderDetails"] {
    padding: 14px !important;
    border-top: 1px solid var(--lv-border-light) !important;
    background: var(--lv-card) !important;
}
[data-testid="stExpanderDetails"] > [data-testid="stVerticalBlock"] { gap: 0.6rem; }

/* File uploader */
[data-testid="stFileUploader"] { width: 100%; }
[data-testid="stFileUploader"] > label { display: none !important; }
[data-testid="stFileUploaderDropzone"] {
    width: 100% !important;
    background: var(--lv-soft) !important;
    border: 1.5px dashed var(--lv-border-strong) !important;
    border-radius: 12px !important;
    padding: 22px 18px !important;
    display: flex !important;
    flex-direction: column !important;
    align-items: center !important;
    justify-content: center !important;
    gap: 9px !important;
    cursor: pointer;
    transition: border-color 0.15s ease, background 0.15s ease;
}
[data-testid="stFileUploaderDropzone"]:hover,
[data-testid="stFileUploaderDropzone"]:focus-within {
    border-color: var(--lv-primary) !important;
    background: #F8EEF0 !important;
}
[data-testid="stFileUploaderDropzone"] button[kind="secondary"] {
    min-height: 38px;
    padding: 8px 16px;
    background: var(--lv-card);
    border-color: var(--lv-border-strong);
    color: var(--lv-primary);
    font-weight: 600;
    box-shadow: 0 1px 2px rgba(40, 35, 38, 0.05);
}
[data-testid="stFileUploaderDropzone"] button[kind="secondary"]:hover {
    background: var(--lv-primary);
    border-color: var(--lv-primary);
    color: #FFFFFF;
}
[data-testid="stFileUploaderDropzoneInstructions"] { text-align: center; }
[data-testid="stFileUploaderDropzoneInstructions"] span,
[data-testid="stFileUploaderDropzoneInstructions"] small {
    font-size: 12px !important;
    color: var(--lv-text-medium) !important;
    line-height: 1.4;
}
[data-testid="stFileUploaderFile"] {
    background: var(--lv-soft);
    border: 1px solid var(--lv-border-light);
    border-radius: 10px;
    padding: 8px 10px;
    margin-top: 8px;
}

/* Chat */
[data-testid="stBottom"] {
    background: linear-gradient(180deg, rgba(245, 241, 240, 0) 0%, var(--lv-bg) 32%) !important;
}
[data-testid="stBottom"] > div { background: transparent !important; }
[data-testid="stBottomBlockContainer"] {
    max-width: var(--lv-content-max) !important;
    width: 100% !important;
    margin: 0 auto !important;
    padding: 10px 36px 22px 36px !important;
}
[data-testid="stChatInput"] { background: transparent !important; border: none !important; }
[data-testid="stChatInput"] > div {
    background: var(--lv-card) !important;
    border: 1px solid var(--lv-border-strong) !important;
    border-radius: 14px !important;
    padding: 8px 8px 8px 16px !important;
    box-shadow: 0 6px 20px rgba(40, 35, 38, 0.07) !important;
    transition: border-color 0.15s ease, box-shadow 0.15s ease;
}
[data-testid="stChatInput"] > div:focus-within {
    border-color: var(--lv-primary) !important;
    box-shadow: 0 0 0 3px rgba(150, 63, 80, 0.13), 0 6px 20px rgba(40, 35, 38, 0.07) !important;
}
[data-testid="stChatInputTextArea"] {
    color: var(--lv-text) !important;
    font-size: 14.5px !important;
    line-height: 1.5 !important;
    caret-color: var(--lv-primary);
}
[data-testid="stChatInputSubmitButton"] {
    border-radius: 10px !important;
    background: var(--lv-primary) !important;
    color: #FFFFFF !important;
    width: 36px !important;
    height: 36px !important;
    padding: 6px !important;
    transition: background 0.15s ease !important;
}
[data-testid="stChatInputSubmitButton"]:hover { background: var(--lv-primary-hover) !important; }
[data-testid="stChatInputSubmitButton"]:disabled {
    background: var(--lv-surface) !important;
    color: var(--lv-text-subtle) !important;
    opacity: 0.8 !important;
}
[data-testid="stChatMessage"] {
    background: var(--lv-card) !important;
    border: 1px solid var(--lv-border) !important;
    border-radius: 14px !important;
    padding: 12px 16px !important;
    gap: 10px !important;
    box-shadow: 0 1px 2px rgba(40, 35, 38, 0.03);
}
[data-testid="stChatMessage"] [data-testid="stChatMessageAvatarUser"],
[data-testid="stChatMessage"] [data-testid="stChatMessageAvatarAssistant"] {
    background: var(--lv-primary-soft) !important;
    color: var(--lv-primary) !important;
}
[data-testid="stChatMessage"] [data-testid="stMarkdownContainer"] p { font-size: 14px; }

/* Spinner */
.stApp [data-testid="stSpinner"] p,
.stApp [data-testid="stSpinner"] span { font-size: 13px; color: var(--lv-text-medium); }

/* Score history chart */
.lv-chart-card {
    background: var(--lv-card);
    border: 1px solid var(--lv-border);
    border-radius: var(--lv-radius-lg);
    box-shadow: var(--lv-shadow-card);
    padding: 20px 22px 14px;
    width: 100%;
}
.lv-chart-head {
    display: flex;
    align-items: flex-start;
    justify-content: space-between;
    gap: 12px;
    flex-wrap: wrap;
    margin-bottom: 6px;
}
.lv-chart-title {
    font-size: 15px;
    font-weight: 700;
    color: var(--lv-text-strong);
    letter-spacing: -0.01em;
    line-height: 1.3;
}
.lv-chart-sub {
    font-size: 12.5px;
    color: var(--lv-text-medium);
    margin-top: 2px;
    line-height: 1.4;
}
.lv-chart-legend {
    display: inline-flex;
    align-items: center;
    gap: 7px;
    font-size: 12px;
    font-weight: 600;
    color: var(--lv-text-medium);
    white-space: nowrap;
    padding-top: 2px;
}
.lv-chart-swatch {
    width: 10px;
    height: 10px;
    border-radius: 50%;
    background: var(--lv-primary);
    box-shadow: 0 0 0 3px var(--lv-primary-soft);
    display: inline-block;
}
.lv-chart-scroll {
    overflow-x: auto;
    margin: 4px -4px 0;
    padding: 0 4px 2px;
}
.lv-chart-svg {
    width: 100%;
    min-width: 480px;
    height: auto;
    display: block;
}
.lv-chart-grid {
    stroke: var(--lv-border-light);
    stroke-width: 1;
}
.lv-chart-axis-label {
    font-size: 11px;
    fill: var(--lv-text-muted);
    font-weight: 500;
    font-family: var(--lv-font);
}
.lv-chart-area { fill: url(#lvScoreFill); }
.lv-chart-line {
    fill: none;
    stroke: var(--lv-primary);
    stroke-width: 2.5;
    stroke-linecap: round;
    stroke-linejoin: round;
}
.lv-chart-dot {
    fill: var(--lv-card);
    stroke: var(--lv-primary);
    stroke-width: 2.4;
}
.lv-chart-dot--latest {
    fill: var(--lv-primary);
    stroke: var(--lv-card);
    stroke-width: 2.4;
    filter: drop-shadow(0 1px 2px rgba(150, 63, 80, 0.35));
}
.lv-chart-value {
    font-size: 11.5px;
    font-weight: 700;
    fill: var(--lv-text-strong);
    font-family: var(--lv-font);
}
.lv-chart-x-label {
    font-size: 11px;
    fill: var(--lv-text-muted);
    font-weight: 500;
    font-family: var(--lv-font);
}

/* ==================================================================
   14. Responsive rules
   ================================================================== */
@media (max-width: 1120px) {
    .lv-cols-5 { grid-template-columns: repeat(3, minmax(0, 1fr)); }
    .lv-cols-4 { grid-template-columns: repeat(2, minmax(0, 1fr)); }
    .lv-overview-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}

@media (max-width: 1024px) {
    [data-testid="stMainBlockContainer"] { padding: 28px 26px 56px 26px !important; }
    .stApp:has([data-testid="stSidebar"][data-collapsed="true"]) [data-testid="stMainBlockContainer"] {
        padding-top: 66px !important;
    }
    [data-testid="stBottomBlockContainer"] { padding: 10px 26px 18px 26px !important; }
}

@media (max-width: 768px) {
    .lv-page-header { flex-direction: column; gap: 10px; }
    .lv-page-meta { margin-top: 0; }
    .lv-quiz-row { column-gap: 14px; }
    .lv-doc-status { flex-wrap: wrap; }
}

@media (max-width: 720px) {
    .lv-cols-5, .lv-cols-4 { grid-template-columns: repeat(2, minmax(0, 1fr)); }
    .lv-cols-3 { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}

@media (max-width: 640px) {
    [data-testid="stMainBlockContainer"] { padding: 20px 16px 44px 16px !important; }
    .stApp:has([data-testid="stSidebar"][data-collapsed="true"]) [data-testid="stMainBlockContainer"] {
        padding-top: 64px !important;
    }
    [data-testid="stBottomBlockContainer"] { padding: 8px 16px 14px 16px !important; }

    [data-testid="stMarkdownContainer"] h1.lv-page-title { font-size: 27px; }
    .lv-page-desc { font-size: 14px; }
    [data-testid="stMarkdownContainer"] h2.lv-section-title { font-size: 18px; }

    [class*="st-key-lv_card_"], .lv-card { padding: 16px !important; border-radius: 14px !important; }
    .lv-metric-grid { gap: 10px; }
    .lv-metric-card { padding: 13px 12px 12px 12px; }
    .lv-metric-head { gap: 8px; margin-bottom: 8px; }
    .lv-metric-icon { width: 30px; height: 30px; border-radius: 9px; }
    .lv-metric-value { font-size: 26px; }
    .lv-upload-head { gap: 12px; }
    .lv-upload-icon { width: 40px; height: 40px; border-radius: 12px; }
    .lv-upload-title { font-size: 16px; }
    .lv-upload-sub { font-size: 13px; }

    .lv-fact-grid { gap: 8px; }
    .lv-fact { padding: 10px; }
    .lv-fact-value { font-size: 14.5px; }
    .lv-doc-top { align-items: flex-start; flex-wrap: wrap; row-gap: 10px; }
    .lv-doc-main { flex: 1 1 180px; }
    .lv-doc-status { width: 100%; padding-top: 0; flex-wrap: wrap; }
    .lv-quiz-frac { display: none !important; }
    .lv-quiz-title, .lv-quiz-meta { white-space: normal; overflow: visible; text-overflow: clip; }
    .lv-quiz-meta { line-height: 1.45; }
    .lv-quiz-row { grid-template-columns: minmax(0, 1fr) auto; column-gap: 12px; }
    .lv-session-item { padding: 9px 10px; gap: 9px; }
    .lv-session-date { width: 38px; height: 42px; }
    [data-testid="stFileUploaderDropzone"] { padding: 18px 12px !important; }
    [class*="st-key-lv_toolbar_"] { padding: 10px 12px !important; flex-wrap: wrap !important; }
    [class*="st-key-lv_toolbar_"] > [data-testid="stElementContainer"]:first-child {
        flex: 1 1 100% !important;
    }
    .lv-review-answers { flex-direction: column; gap: 4px; }
    .lv-topic-row { flex-wrap: wrap; gap: 8px; }
    .lv-empty { padding: 14px 8px 8px 8px; }
    [class*="st-key-lv_quiz_row_"], [class*="st-key-lv_attempt_row_"] { padding: 9px 10px 9px 12px !important; }
    [data-testid="stExpander"] summary { padding: 11px 12px !important; }
    [data-testid="stExpanderDetails"] { padding: 12px !important; }
}

@media (max-width: 460px) {
    .lv-fact-grid { grid-template-columns: 1fr; }
    .lv-overview-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
    .lv-doc-icon { width: 38px; height: 38px; }
    .lv-metric-value { font-size: 24px; }
    .lv-quiz-title { font-size: 13px; }
    .lv-plan-progress-meta { flex-direction: column; align-items: flex-start; gap: 2px; }
}

@media (max-width: 340px) {
    .lv-cols-5, .lv-cols-4, .lv-cols-3 { grid-template-columns: 1fr; }
}

@media (prefers-reduced-motion: reduce) {
    *, *::before, *::after {
        transition-duration: 0.01ms !important;
        animation-duration: 0.01ms !important;
        scroll-behavior: auto !important;
    }
}
"""

_CSS_CACHE: str | None = None


def get_css() -> str:
    """Return the complete global stylesheet wrapped in a ``<style>`` tag."""
    global _CSS_CACHE
    if _CSS_CACHE is None:
        variables = css_variables()
        # Additional semantic aliases that are not part of the core token block.
        extra = (
            f"    --lv-success-text: {SUCCESS_TEXT};\n"
            f"    --lv-warning-text: {WARNING_TEXT_STRONG};\n"
            f"    --lv-info-bg: {INFO_BG};\n"
            f"    --lv-info-border: {INFO_BORDER};\n"
            f"    --lv-info-text: {INFO_TEXT};\n"
        )
        augmented = variables[: -len("}")] + extra + "}"
        css = _CSS.replace("__VARS__", augmented)
        _CSS_CACHE = f"<style>\n{css}\n</style>"
    return _CSS_CACHE
