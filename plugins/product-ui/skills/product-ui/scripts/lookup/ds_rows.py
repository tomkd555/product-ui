# Modified from ui-ux-pro-max-skill (MIT, Next Level Builder); licence: ../../data/LICENSE.ui-ux-pro-max.txt
"""The palette notes, the effects' check names and the font rows of a design system."""

import colour
import validate_tokens
from core import search

# ============ ADAPTATION TO THIS SKILL ============
NEUTRAL_MAX_CHROMA = 0.012  # rule 1 of references/tokens-format.md


# The lightness of each neutral when a row with a dark ground is printed for a light screen.
LIGHT_SCREEN = {
    "color.background": 1.0,
    "color.foreground": 0.25,
    "color.muted": 0.96,
    "color.border": 0.90,
}


EFFECT_PATTERNS = [
    ("S13", r"glass|backdrop[- ]?(blur|filter)|frosted"),
    ("S12", r"gradient text|text gradient|bg-clip-text|background-clip:\s*text"),
    ("S3", r"(purple|violet)[^.;]*gradient|gradient[^.;]*(purple|violet)"),
]


def _oklch_text(light: float, chroma: float, hue: float) -> str:
    return f"oklch({round(light * 100, 1):g}% {round(chroma, 3):g} {round(hue, 1):g})"


def _default_note(value: str, text: str = "") -> str:
    name = colour.match_default(value)
    if not name:
        return ""
    kind = f"Tailwind {name}" if "-" in name else f"the default {name}"
    note = f"equals {kind}; T20 warns on it unless the provenance starts with brand:, reference: or user:"
    cleared = colour.clearing_value(
        value, text=text or None
    )  # the value validate_tokens.py names in its T20 message
    if cleared:
        note += f". Value for tokens.json: {cleared}, the same hue and chroma at the nearest darker lightness that matches no default"
        if text:
            note += " and keeps 4.5:1 under the On Primary text"
    return note


def is_japanese_row(row: dict) -> bool:
    """Return True when the heading or body family of a pairing row is on the Japanese list (T22)."""
    return any(
        ja in row.get(col, "").lower()
        for col in ("Heading Font", "Body Font")
        for ja in validate_tokens.JA_FAMILIES
    )


def search_typography(query: str, max_results: int, keep=None) -> dict:
    """Search typography.csv; with a row filter and no match, take the best-ranked row for the query "japanese legible"."""
    result = search(query, "typography", max_results, keep)
    if result["results"] or not keep:
        return result
    result = search("japanese legible", "typography", max_results, keep)
    result["query"] = (
        f"{query} (no Japanese pairing matched it; the Japanese pairings are shown)"
    )
    return result


def japanese_filter(lang: str):
    """Return the row filter that --lang selects (Japanese rows for ja), or None."""
    return is_japanese_row if (lang or "").strip().lower().startswith("ja") else None


def font_rejected(row: dict) -> str:
    """Return the T5 reason when a pairing row names a forbidden family, else ''."""
    named = [row.get(col, "") for col in ("Heading Font", "Body Font")]
    bad = [
        font
        for font in named
        if font.strip().lower() in validate_tokens.FORBIDDEN_FAMILIES
    ]
    return f"T5: {', '.join(bad)} is on the forbidden list" if bad else ""


def mark_default_colours(rows: list) -> list:
    """Add a "<Key> note" field to each colour row whose Primary or Accent equals a Tailwind default; return the rows."""
    for row in rows:
        for key in ("Primary", "Accent"):
            if row.get(key, "").startswith("#"):
                value = _oklch_text(*colour.hex_to_oklch(row[key]))
                note = _default_note(value)
                if note:
                    row[f"{key} note"] = f"{value} {note}"
    return rows
