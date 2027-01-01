"""Lab2Viva icon system — UI Rebuild 3.0.

Two complementary, offline-safe icon layers:

1. **Inline SVG icons** (this registry) for custom HTML components.  They
   inherit ``currentColor`` so CSS controls colour, and share one 24x24 grid
   with a consistent 1.75 stroke width.  No emoji, no icon fonts, no network.

2. **Native Streamlit Material icons** (``NAV_ICONS`` / ``MATERIAL``) for
   native widgets such as ``st.button(icon=...)``.  Streamlit 1.69 bundles the
   "Material Symbols Rounded" font locally, so these work offline as long as
   the stylesheet does not override the icon font-family (the rebuilt CSS
   explicitly protects ``[data-testid="stIconMaterial"]``).
"""

from __future__ import annotations

# ----------------------------------------------------------------------
# Lucide-style path data on a 24x24 grid (stroke-based)
# ----------------------------------------------------------------------
_ICON_PATHS: dict[str, str] = {
    # Navigation / primary concepts
    "dashboard": (
        '<rect width="7" height="9" x="3" y="3" rx="1"/>'
        '<rect width="7" height="5" x="14" y="3" rx="1"/>'
        '<rect width="7" height="9" x="14" y="12" rx="1"/>'
        '<rect width="7" height="5" x="3" y="16" rx="1"/>'
    ),
    "documents": (
        '<path d="M15 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7Z"/>'
        '<path d="M14 2v4a2 2 0 0 0 2 2h4"/>'
        '<path d="M10 9H8"/><path d="M16 13H8"/><path d="M16 17H8"/>'
    ),
    "chat": (
        '<path d="M14 9a2 2 0 0 1-2 2H6l-4 4V4a2 2 0 0 1 2-2h8a2 2 0 0 1 2 2z"/>'
        '<path d="M18 9h2a2 2 0 0 1 2 2v11l-4-4h-6a2 2 0 0 1-2-2v-1"/>'
    ),
    "calendar": (
        '<path d="M8 2v4"/><path d="M16 2v4"/>'
        '<rect width="18" height="18" x="3" y="4" rx="2"/><path d="M3 10h18"/>'
    ),
    "calendar-days": (
        '<path d="M8 2v4"/><path d="M16 2v4"/>'
        '<rect width="18" height="18" x="3" y="4" rx="2"/><path d="M3 10h18"/>'
        '<path d="M8 14h.01"/><path d="M12 14h.01"/><path d="M16 14h.01"/>'
        '<path d="M8 18h.01"/><path d="M12 18h.01"/><path d="M16 18h.01"/>'
    ),
    "quiz": (
        '<rect width="8" height="4" x="8" y="2" rx="1" ry="1"/>'
        '<path d="M16 4h2a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2h2"/>'
        '<path d="m9 14 2 2 4-4"/>'
    ),
    "chart": (
        '<path d="M3 3v16a2 2 0 0 0 2 2h16"/>'
        '<path d="M18 17V9"/><path d="M13 17V5"/><path d="M8 17v-3"/>'
    ),
    # Actions
    "upload": (
        '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/>'
        '<polyline points="17 8 12 3 7 8"/><line x1="12" x2="12" y1="3" y2="15"/>'
    ),
    "cloud-upload": (
        '<path d="M12 13v8"/>'
        '<path d="M4 14.899A7 7 0 1 1 15.71 8h1.79a4.5 4.5 0 0 1 2.5 8.242"/>'
        '<path d="m8 17 4-4 4 4"/>'
    ),
    "trash": (
        '<path d="M3 6h18"/>'
        '<path d="M19 6v14c0 1-1 2-2 2H7c-1 0-2-1-2-2V6"/>'
        '<path d="M8 6V4c0-1 1-2 2-2h4c1 0 2 1 2 2v2"/>'
        '<line x1="10" x2="10" y1="11" y2="17"/>'
        '<line x1="14" x2="14" y1="11" y2="17"/>'
    ),
    "refresh": (
        '<path d="M3 12a9 9 0 0 1 9-9 9.75 9.75 0 0 1 6.74 2.74L21 8"/>'
        '<path d="M21 3v5h-5"/>'
        '<path d="M21 12a9 9 0 0 1-9 9 9.75 9.75 0 0 1-6.74-2.74L3 16"/>'
        '<path d="M8 16H3v5"/>'
    ),
    "eye": (
        '<path d="M2.062 12.348a1 1 0 0 1 0-.696 10.75 10.75 0 0 1 19.876 0 1 1 0 0 1 0 .696 10.75 10.75 0 0 1-19.876 0"/>'
        '<circle cx="12" cy="12" r="3"/>'
    ),
    "layers": (
        '<path d="M12.83 2.18a2 2 0 0 0-1.66 0L2.6 6.08a1 1 0 0 0 0 1.83l8.58 3.91a2 2 0 0 0 1.66 0l8.58-3.9a1 1 0 0 0 0-1.83z"/>'
        '<path d="M2 12a1 1 0 0 0 .58.91l8.6 3.91a2 2 0 0 0 1.65 0l8.58-3.9A1 1 0 0 0 22 12"/>'
        '<path d="M2 17a1 1 0 0 0 .58.91l8.6 3.91a2 2 0 0 0 1.65 0l8.58-3.9A1 1 0 0 0 22 17"/>'
    ),
    "search": (
        '<circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3"/>'
    ),
    "sparkles": (
        '<path d="M9.937 15.5A2 2 0 0 0 8.5 14.063l-6.135-1.582a.5.5 0 0 1 0-.962L8.5 9.936A2 2 0 0 0 9.937 8.5l1.582-6.135a.5.5 0 0 1 .963 0L14.063 8.5A2 2 0 0 0 15.5 9.937l6.135 1.581a.5.5 0 0 1 0 .964L15.5 14.063a2 2 0 0 0-1.437 1.437l-1.582 6.135a.5.5 0 0 1-.963 0z"/>'
        '<path d="M20 3v4"/><path d="M22 5h-4"/><path d="M4 17v2"/><path d="M5 18H3"/>'
    ),
    "play": '<polygon points="6 3 20 12 6 21 6 3"/>',
    # Status and metadata
    "check-circle": (
        '<circle cx="12" cy="12" r="10"/><path d="m9 12 2 2 4-4"/>'
    ),
    "check": '<path d="M20 6 9 17l-5-5"/>',
    "alert": (
        '<circle cx="12" cy="12" r="10"/>'
        '<line x1="12" x2="12" y1="8" y2="12"/>'
        '<line x1="12" x2="12.01" y1="16" y2="16"/>'
    ),
    "warning": (
        '<path d="m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3"/>'
        '<path d="M12 9v4"/><path d="M12 17h.01"/>'
    ),
    "info": (
        '<circle cx="12" cy="12" r="10"/>'
        '<path d="M12 16v-4"/><path d="M12 8h.01"/>'
    ),
    "clock": (
        '<circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/>'
    ),
    "history": (
        '<path d="M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8"/>'
        '<path d="M3 3v5h5"/><path d="M12 7v5l4 2"/>'
    ),
    "target": (
        '<circle cx="12" cy="12" r="10"/><circle cx="12" cy="12" r="6"/>'
        '<circle cx="12" cy="12" r="2"/>'
    ),
    "trophy": (
        '<path d="M6 9H4.5a2.5 2.5 0 0 1 0-5H6"/>'
        '<path d="M18 9h1.5a2.5 2.5 0 0 0 0-5H18"/>'
        '<path d="M4 22h16"/>'
        '<path d="M10 14.66V17c0 .55-.47.98-.97 1.21C7.85 18.75 7 20.24 7 22"/>'
        '<path d="M14 14.66V17c0 .55.47.98.97 1.21C16.15 18.75 17 20.24 17 22"/>'
        '<path d="M18 2H6v7a6 6 0 0 0 12 0V2Z"/>'
    ),
    "library": (
        '<path d="m16 6 4 14"/><path d="M12 6v14"/><path d="M8 8v12"/>'
        '<path d="M4 4v16"/>'
    ),
    "book-open": (
        '<path d="M12 7v14"/>'
        '<path d="M3 18a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1h5a4 4 0 0 1 4 4 4 4 0 0 1 4-4h5a1 1 0 0 1 1 1v13a1 1 0 0 1-1 1h-6a3 3 0 0 0-3 3 3 3 0 0 0-3-3z"/>'
    ),
    "graduation-cap": (
        '<path d="M21.42 10.922a1 1 0 0 0-.019-1.838L12.83 5.18a2 2 0 0 0-1.66 0L2.6 9.08a1 1 0 0 0 0 1.832l8.57 3.908a2 2 0 0 0 1.66 0z"/>'
        '<path d="M22 10v6"/>'
        '<path d="M6 12.5V16a6 3 0 0 0 12 0v-3.5"/>'
    ),
    "inbox": (
        '<polyline points="22 12 16 12 14 15 10 15 8 12 2 12"/>'
        '<path d="M5.45 5.11 2 12v6a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2v-6l-3.45-6.89A2 2 0 0 0 16.76 4H7.24a2 2 0 0 0-1.79 1.11z"/>'
    ),
    "user": (
        '<path d="M19 21v-2a4 4 0 0 0-4-4H9a4 4 0 0 0-4 4v2"/>'
        '<circle cx="12" cy="7" r="4"/>'
    ),
    # Arrows / chevrons
    "arrow-right": '<path d="M5 12h14"/><path d="m12 5 7 7-7 7"/>',
    "arrow-left": '<path d="M19 12H5"/><path d="m12 19-7-7 7-7"/>',
    "arrow-up-right": '<path d="M7 7h10v10"/><path d="M7 17 17 7"/>',
    "chevron-right": '<path d="m9 18 6-6-6-6"/>',
    "chevron-left": '<path d="m15 18-6-6 6-6"/>',
    "x": '<path d="M18 6 6 18"/><path d="m6 6 12 12"/>',
}

# Backwards-friendly aliases
_ALIASES = {
    "activity": "chart",
    "delete": "trash",
    "timer": "clock",
    "trash-2": "trash",
    "check_circle": "check-circle",
    "circle-check": "check-circle",
    "refresh-cw": "refresh",
    "book": "book-open",
    "practice": "quiz",
    "progress": "chart",
}

ICON_NAMES = sorted(set(_ICON_PATHS) | set(_ALIASES))

_SVG_TEMPLATE = (
    '<svg class="{cls}" width="{w}" height="{h}" viewBox="0 0 24 24" fill="none" '
    'stroke="currentColor" stroke-width="{stroke}" stroke-linecap="round" '
    'stroke-linejoin="round" aria-hidden="true" focusable="false"{style}>{paths}</svg>'
)


def _resolve(name: str) -> str:
    key = name.strip().lower()
    key = _ALIASES.get(key, key)
    if key not in _ICON_PATHS:
        raise KeyError(f"Unknown icon: {name!r}")
    return _ICON_PATHS[key]


def svg_icon(
    name: str,
    size: int = 18,
    *,
    stroke: float = 1.75,
    color: str | None = None,
    class_name: str = "lv-icon",
) -> str:
    """Return a self-contained inline SVG string for ``name``.

    The icon inherits text colour through ``currentColor``.  Passing an
    explicit ``color`` is only needed for standalone SVGs outside HTML.
    """
    style = f' style="color:{color}"' if color else ""
    return _SVG_TEMPLATE.format(
        cls=class_name,
        w=size,
        h=size,
        stroke=stroke,
        style=style,
        paths=_resolve(name),
    )


def get_icon(
    name: str,
    width: int | None = None,
    height: int | None = None,
    color: str | None = None,
    *,
    size: int | None = None,
    stroke: float = 1.75,
) -> str:
    """Look up an inline SVG icon by name (backwards-compatible signature)."""
    w = size or width or height or 18
    h = size or height or width or 18
    style = f' style="color:{color}"' if color else ""
    return _SVG_TEMPLATE.format(
        cls="lv-icon",
        w=w,
        h=h,
        stroke=stroke,
        style=style,
        paths=_resolve(name),
    )


# ----------------------------------------------------------------------
# Brand mark — burgundy tile with an academic cap glyph
# ----------------------------------------------------------------------
def brand_mark(size: int = 36) -> str:
    """Return the Lab2Viva brand mark (rounded tile + graduation cap)."""
    return (
        f'<svg class="lv-brand-svg" width="{size}" height="{size}" viewBox="0 0 40 40" '
        'fill="none" xmlns="http://www.w3.org/2000/svg" aria-hidden="true" focusable="false">'
        '<defs><linearGradient id="lv-brand-grad" x1="4" y1="2" x2="36" y2="38" '
        'gradientUnits="userSpaceOnUse">'
        '<stop stop-color="#A64A5C"/><stop offset="1" stop-color="#843447"/>'
        '</linearGradient></defs>'
        '<rect width="40" height="40" rx="11" fill="url(#lv-brand-grad)"/>'
        '<path d="M20 10.6 31.2 15.6 20 20.6 8.8 15.6 20 10.6Z" fill="#FFFFFF"/>'
        '<path d="M13.6 19.1v4.7c0 1.85 2.87 3.35 6.4 3.35s6.4-1.5 6.4-3.35v-4.7" '
        'stroke="#FFFFFF" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"/>'
        '<path d="M31.2 15.6v5.2" stroke="#FFFFFF" stroke-width="2.1" stroke-linecap="round"/>'
        '</svg>'
    )


# ----------------------------------------------------------------------
# Native Streamlit Material icon names (Material Symbols Rounded)
# ----------------------------------------------------------------------
MATERIAL: dict[str, str] = {
    "dashboard": ":material/space_dashboard:",
    "documents": ":material/folder_open:",
    "chat": ":material/forum:",
    "planner": ":material/calendar_month:",
    "practice": ":material/quiz:",
    "progress": ":material/monitoring:",
    "upload": ":material/upload:",
    "sync": ":material/sync:",
    "refresh": ":material/refresh:",
    "delete": ":material/delete:",
    "layers": ":material/layers:",
    "arrow_forward": ":material/arrow_forward:",
    "arrow_back": ":material/arrow_back:",
    "add": ":material/add:",
    "expand_more": ":material/expand_more:",
    "check": ":material/check:",
    "close": ":material/close:",
    "open_in_new": ":material/open_in_new:",
}

# Native icons for the six primary destinations
NAV_ICONS: dict[str, str] = {
    "Dashboard": MATERIAL["dashboard"],
    "Documents": MATERIAL["documents"],
    "AI Chat": MATERIAL["chat"],
    "Study Planner": MATERIAL["planner"],
    "Practice Tests": MATERIAL["practice"],
    "Progress": MATERIAL["progress"],
}

# Semantic inline icons keyed by page name (for custom markup)
NAV_INLINE_ICONS: dict[str, str] = {
    "Dashboard": "dashboard",
    "Documents": "documents",
    "AI Chat": "chat",
    "Study Planner": "calendar-days",
    "Practice Tests": "quiz",
    "Progress": "chart",
}
