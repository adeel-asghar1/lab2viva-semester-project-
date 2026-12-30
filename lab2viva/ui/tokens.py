"""Lab2Viva design tokens — UI Rebuild 3.0 (Burgundy + Stone).

Single source of truth for color, typography, spacing, radii, elevation,
and layout measurements.  CSS custom properties are generated from these
values so Python-side components and the stylesheet share the same palette.
"""

# ----------------------------------------------------------------------
# Brand palette (definitive)
# ----------------------------------------------------------------------
PRIMARY = "#963F50"          # Burgundy — primary actions, active states
PRIMARY_HOVER = "#7E3242"    # Darker burgundy on hover
PRIMARY_ACTIVE = "#6C2937"   # Pressed state
MAIN_BACKGROUND = "#F5F1F0"  # Warm stone canvas
CARD_SURFACE = "#FFFFFF"     # Cards and raised surfaces
SOFT_ACCENT = "#F0E2E5"      # Pale rose — selected / soft highlights
MAIN_TEXT = "#282326"        # Charcoal — headings and key figures
SECONDARY_TEXT = "#96878B"   # Muted mauve-grey — metadata, placeholders
BORDER = "#E8DCDC"           # Soft warm border

# ----------------------------------------------------------------------
# Complementary neutrals (warm, never blue/purple/teal)
# ----------------------------------------------------------------------
SOFT_SURFACE = "#FAF7F7"       # Quiet inset surface
SURFACE_VARIANT = "#F2ECEB"    # Progress tracks, subtle fills
SIDEBAR_BACKGROUND = "#FCFBFB"  # Sidebar sits just above the stone canvas
SOFT_ACCENT_STRONG = "#E7D3D8"  # Hover on soft-rose elements
BORDER_LIGHT = "#F1E8E8"       # Hairline separators
BORDER_STRONG = "#D9CACE"      # Input / secondary button outlines
TEXT_STRONG = "#1E191C"        # Display headings
TEXT_BODY = "#3D3538"          # Default paragraph text
TEXT_MEDIUM = "#776A6E"        # Readable supporting copy (>= 4.5:1)
TEXT_SUBTLE = "#B0A3A6"        # Decorative / disabled hints

# ----------------------------------------------------------------------
# Semantic tones (restrained, warm-compatible)
# ----------------------------------------------------------------------
SUCCESS = "#2E7D5B"
SUCCESS_BG = "#EAF4EF"
SUCCESS_BORDER = "#C9E2D5"
WARNING = "#946A17"
WARNING_BG = "#FBF3E2"
WARNING_BORDER = "#EEDFBA"
ERROR = "#B5473E"
ERROR_BG = "#F9E9E7"
ERROR_BORDER = "#EFCBC6"

# ----------------------------------------------------------------------
# Typography
# ----------------------------------------------------------------------
FONT_STACK = (
    'Inter, ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, '
    '"Segoe UI", sans-serif'
)
PAGE_TITLE_SIZE = "30px"
SECTION_TITLE_SIZE = "19px"
CARD_TITLE_SIZE = "16px"
BODY_SIZE = "14px"
SMALL_SIZE = "12.5px"
METRIC_VALUE_SIZE = "30px"

# ----------------------------------------------------------------------
# Shape, spacing, elevation
# ----------------------------------------------------------------------
RADIUS_SM = "8px"
RADIUS_MD = "10px"
RADIUS_CARD = "14px"
RADIUS_XL = "18px"
RADIUS_BADGE = "999px"

SPACE_XS = "4px"
SPACE_S = "8px"
SPACE_M = "12px"
SPACE_L = "16px"
SPACE_XL = "20px"
SPACE_XXL = "28px"

SHADOW_CARD = "0 1px 2px rgba(40, 35, 38, 0.04), 0 1px 3px rgba(40, 35, 38, 0.03)"
SHADOW_HOVER = "0 10px 28px rgba(40, 35, 38, 0.08)"
SHADOW_POP = "0 16px 40px rgba(40, 35, 38, 0.14)"

# ----------------------------------------------------------------------
# Layout
# ----------------------------------------------------------------------
SIDEBAR_WIDTH = "252px"
CONTENT_MAX_WIDTH = "1400px"
CONTENT_PADDING_DESKTOP = "36px"
CONTENT_PADDING_TABLET = "26px"
CONTENT_PADDING_MOBILE = "16px"

MAX_FILE_SIZE_MB = 15  # mirrors .streamlit/config.toml maxUploadSize

# ----------------------------------------------------------------------
# CSS custom properties
# ----------------------------------------------------------------------
_VARIABLES = {
    "primary": PRIMARY,
    "primary-hover": PRIMARY_HOVER,
    "primary-active": PRIMARY_ACTIVE,
    "primary-soft": SOFT_ACCENT,
    "primary-soft-strong": SOFT_ACCENT_STRONG,
    "bg": MAIN_BACKGROUND,
    "card": CARD_SURFACE,
    "sidebar": SIDEBAR_BACKGROUND,
    "soft": SOFT_SURFACE,
    "surface": SURFACE_VARIANT,
    "border": BORDER,
    "border-light": BORDER_LIGHT,
    "border-strong": BORDER_STRONG,
    "text": MAIN_TEXT,
    "text-strong": TEXT_STRONG,
    "text-body": TEXT_BODY,
    "text-medium": TEXT_MEDIUM,
    "text-muted": SECONDARY_TEXT,
    "text-subtle": TEXT_SUBTLE,
    "success": SUCCESS,
    "success-bg": SUCCESS_BG,
    "success-border": SUCCESS_BORDER,
    "warning": WARNING,
    "warning-bg": WARNING_BG,
    "warning-border": WARNING_BORDER,
    "danger": ERROR,
    "danger-bg": ERROR_BG,
    "danger-border": ERROR_BORDER,
    "radius-sm": RADIUS_SM,
    "radius-md": RADIUS_MD,
    "radius-lg": RADIUS_CARD,
    "radius-xl": RADIUS_XL,
    "radius-pill": RADIUS_BADGE,
    "shadow-sm": "0 1px 2px rgba(40, 35, 38, 0.05)",
    "shadow-card": SHADOW_CARD,
    "shadow-hover": SHADOW_HOVER,
    "shadow-pop": SHADOW_POP,
    "font": FONT_STACK,
    "sidebar-w": SIDEBAR_WIDTH,
    "content-max": CONTENT_MAX_WIDTH,
}


def css_variables() -> str:
    """Return the ``:root`` custom-property block for the stylesheet."""
    lines = "\n".join(f"    --lv-{name}: {value};" for name, value in _VARIABLES.items())
    return f":root {{\n{lines}\n}}"


def tone_colors(tone: str) -> tuple[str, str, str]:
    """Return (foreground, background, border) for a semantic tone name."""
    palette = {
        "accent": (PRIMARY, SOFT_ACCENT, "#E3CED3"),
        "success": (SUCCESS, SUCCESS_BG, SUCCESS_BORDER),
        "warning": (WARNING, WARNING_BG, WARNING_BORDER),
        "danger": (ERROR, ERROR_BG, ERROR_BORDER),
        "neutral": (TEXT_MEDIUM, SURFACE_VARIANT, BORDER),
    }
    return palette.get(tone, palette["neutral"])
