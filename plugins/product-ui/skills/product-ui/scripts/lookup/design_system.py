#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# Modified from ui-ux-pro-max-skill (MIT, Next Level Builder); licence: ../../data/LICENSE.ui-ux-pro-max.txt
"""
Design System Generator - Aggregates search results and applies reasoning
to generate comprehensive design system recommendations.

Usage:
    from design_system import generate_design_system
    result = generate_design_system("SaaS dashboard", "My Project")

    # With persistence (Master + Overrides pattern)
    result = generate_design_system("SaaS dashboard", "My Project", persist=True)
    result = generate_design_system("SaaS dashboard", "My Project", persist=True, page="dashboard")
"""

import io
import re
import sys
from pathlib import Path

sys.path.insert(
    0, str(Path(__file__).resolve().parent.parent)
)  # colour.py and validate_tokens.py live in scripts/

import colour  # noqa: E402
from core import search  # noqa: E402
from ds_console import (  # noqa: E402
    DESKTOP_QUERY_WORDS,
    colors_entry,
    format_ascii_box,
    format_markdown,
    style_entry,
)
from ds_master import format_master_md  # noqa: E402
from ds_pages import format_page_override_md  # noqa: E402
from ds_reasoning import ReasoningSearch  # noqa: E402
from ds_rows import (  # noqa: E402
    EFFECT_PATTERNS,
    LIGHT_SCREEN,
    NEUTRAL_MAX_CHROMA,
    _default_note,
    _oklch_text,
    font_rejected,
    japanese_filter,
)

# Force UTF-8 for stdout/stderr to handle emojis/box-drawing chars on Windows (cp1252 default)
if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
if sys.stderr.encoding and sys.stderr.encoding.lower() != "utf-8":
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8")


def palette_rows(colors: dict) -> list:
    """Return the colour rows in this skill's vocabulary: oklch value and tokens.json key.

    Each row is a dict with label, key, shown_key, value, swatch (a hex value for the
    terminal swatch) and note (the default colour the value equals, or ""). Secondary
    and Ring have no slot in tokens.json and are dropped. The neutrals take the primary
    hue and cap chroma at 0.012. The ground is white and the text is at a lightness of
    30% or under, as on production screens; muted and border keep the CSV lightness. A
    row with a dark ground is printed for a light screen.
    """

    def parse(key):
        return (
            colour.hex_to_oklch(colors[key])
            if colors.get(key, "").startswith("#")
            else None
        )

    primary = parse("primary")
    hue = primary[2] if primary else 0.0
    ground = parse("background")
    dark = ground is not None and ground[0] < 0.5

    def neutral(source, lightness=None):
        light, chroma, _ = source
        light = light if lightness is None else lightness
        if light >= 0.999:
            return "oklch(100% 0 0)"  # white holds no chroma
        return _oklch_text(light, min(chroma, NEUTRAL_MAX_CHROMA), hue)

    spec = [
        ("Primary", "primary", "color.primary"),
        ("On Primary", "on_primary", "color.primary_foreground"),
        ("Accent/CTA", "accent", "color.accent"),
        ("Background", "background", "color.background"),
        ("Foreground", "foreground", "color.foreground"),
        ("Muted", "muted", "color.muted"),
        ("Muted Foreground", "foreground", "color.muted_foreground"),
        ("Border", "border", "color.border"),
        ("Destructive", "destructive", "color.destructive"),
    ]
    rows = []
    for label, source_key, key in spec:
        source = parse(source_key)
        if source is None:
            continue
        if key in (
            "color.primary",
            "color.primary_foreground",
            "color.accent",
            "color.destructive",
        ):
            value = _oklch_text(*source)
        elif key == "color.muted_foreground":
            value = neutral(source, 0.52)
        elif dark:
            value = neutral(source, LIGHT_SCREEN[key])
        elif key == "color.background":
            value = neutral(source, 1.0)
        elif key == "color.foreground":
            value = neutral(source, min(source[0], 0.30))
        else:
            value = neutral(source)
        on_primary = parse("on_primary")
        note = ""
        if key == "color.primary":
            note = _default_note(value, _oklch_text(*on_primary) if on_primary else "")
        elif key == "color.accent":
            note = _default_note(value)
        shown_key = key + " (brand-accent)" if key == "color.accent" else key
        rows.append(
            {
                "label": label,
                "key": key,
                "shown_key": shown_key,
                "value": value,
                "swatch": colors.get(source_key, ""),
                "note": note,
            }
        )
    return rows


def effect_checks(effects: str) -> list:
    """Return the Step 4 checks (S13, S12, S14, S3) that warn on a pattern the effects text names."""
    lowered = (effects or "").lower()
    return [check for check, pattern in EFFECT_PATTERNS if re.search(pattern, lowered)]


def mark_rejected_fonts(rows: list) -> list:
    """Add a Rejected field to each pairing row that names a forbidden family; return the rows."""
    for row in rows:
        reason = font_rejected(row)
        if reason:
            row["Rejected"] = reason
    return rows


def _checks_line(effects: str) -> str:
    checks = effect_checks(effects)
    return (
        f"Step 4 checks that warn on these effects: {', '.join(checks)}"
        if checks
        else ""
    )


# The product types a desktop window belongs to, in order, and the words that bring their rows into the search.
DESKTOP_PRODUCT_TYPES = (
    "Productivity Tool",
    "Notes & Writing App",
    "Developer Tool / IDE",
    "Scanner & Document Manager",
    "Photo Editor & Filters",
    "Short Video Editor",
)


class DesignSystemGenerator(ReasoningSearch):
    """Generates design system recommendations from aggregated searches."""

    def __init__(self):
        self.reasoning_data = self._load_reasoning()

    def _desktop_product(self, query: str) -> dict:
        """The product search of a desktop window: rows of the productivity, editor and office tool types come first.

        The query takes the words of those rows, so that a diagram editor or a form designer reaches them, and the
        ranked rows are put in order of type; the first productivity row stands in when none of the top rows is one.
        """
        ranked = search(f"{query} {DESKTOP_QUERY_WORDS}", "product", 10)
        rows = sorted(
            ranked.get("results", []),
            key=lambda row: row.get("Product Type") not in DESKTOP_PRODUCT_TYPES,
        )
        if not rows or rows[0].get("Product Type") not in DESKTOP_PRODUCT_TYPES:
            fallback = search(DESKTOP_PRODUCT_TYPES[0], "product", 1).get("results", [])
            rows = fallback + rows
        return {**ranked, "query": query, "count": len(rows[:1]), "results": rows[:1]}

    def generate(
        self,
        query: str,
        project_name: str = None,
        surface: str = "saas",
        lang: str = None,
    ) -> dict:
        """Generate complete design system recommendation."""
        category, product_result = self._product_category(surface, query)

        # Step 2: Get reasoning rules for this category
        reasoning = self._apply_reasoning(category, {})
        style_priority = reasoning.get("style_priority", [])

        # Step 3: Multi-domain search with style priority hints
        search_results = self._multi_domain_search(
            query, style_priority, japanese_filter(lang)
        )
        search_results["product"] = product_result  # Reuse product search

        # Step 4: Select best matches from each domain using priority
        style_results = self._extract_results(search_results.get("style", {}))
        color_results = self._extract_results(search_results.get("color", {}))
        typography_results = self._extract_results(search_results.get("typography", {}))
        landing_results = self._extract_results(search_results.get("landing", {}))

        best_style = self._select_best_match(
            style_results, reasoning.get("style_priority", [])
        )
        best_color, best_typography, best_landing = self._pick_palette_fonts_landing(
            category, color_results, typography_results, surface, landing_results
        )

        # Step 5: Build final recommendation
        # Combine effects from both reasoning and style search
        style_effects = best_style.get("Effects & Animation", "")
        reasoning_effects = reasoning.get("key_effects", "")
        combined_effects = style_effects if style_effects else reasoning_effects

        return {
            "project_name": project_name or query.upper(),
            "surface": surface,
            "category": category,
            "pattern": {
                "name": best_landing.get(
                    "Pattern Name", reasoning.get("pattern", "Hero + Features + CTA")
                ),
                "sections": best_landing.get("Section Order", "Hero > Features > CTA"),
                "cta_placement": best_landing.get(
                    "Primary CTA Placement", "Above fold"
                ),
                "color_strategy": best_landing.get("Color Strategy", ""),
                "conversion": best_landing.get("Conversion Optimization", ""),
            },
            "style": style_entry(best_style, style_effects),
            "colors": colors_entry(best_color),
            "typography": {
                "heading": best_typography.get("Heading Font", ""),
                "body": best_typography.get("Body Font", ""),
                "mood": best_typography.get(
                    "Mood/Style Keywords", reasoning.get("typography_mood", "")
                ),
                "best_for": best_typography.get("Best For", ""),
                "google_fonts_url": best_typography.get("Google Fonts URL", ""),
                "css_import": best_typography.get("CSS Import", ""),
            },
            "key_effects": combined_effects,
            "anti_patterns": reasoning.get("anti_patterns", ""),
            "decision_rules": reasoning.get("decision_rules", {}),
            "severity": reasoning.get("severity", "MEDIUM"),
        }

    def _product_category(self, surface, query):
        """The product search for a query and the category it gives."""
        # Step 1: First search product to get category
        if surface == "desktop":
            product_result = self._desktop_product(query)
        else:
            product_result = search(query, "product", 1)
        product_results = product_result.get("results", [])
        category = "General"
        if product_results:
            category = product_results[0].get("Product Type", "General")
        return category, product_result

    def _pick_palette_fonts_landing(
        self, category, color_results, typography_results, surface, landing_results
    ):
        """The palette, the font pairing and the landing pattern for a category."""
        # The keyword search can rank a palette of another product type first ("team" finds a sports club).
        best_color = self._category_color(category) or (
            color_results[0] if color_results else {}
        )
        best_typography = next(
            (row for row in typography_results if not font_rejected(row)), {}
        )
        if surface == "desktop":
            # references/desktop.md fixes the face of a desktop window; a web font would also meet the window's CSP.
            best_typography = {
                "Heading Font": "Segoe UI Variable, Yu Gothic UI",
                "Body Font": "Segoe UI Variable, Yu Gothic UI",
                "Mood/Style Keywords": "the Windows user-interface faces (references/desktop.md, Look)",
            }
        best_landing = landing_results[0] if landing_results else {}
        return best_color, best_typography, best_landing


# ============ MAIN ENTRY POINT ============
def generate_design_system(
    query: str,
    project_name: str = None,
    output_format: str = "ascii",
    persist: bool = False,
    page: str = None,
    output_dir: str = None,
    surface: str = "saas",
    lang: str = None,
) -> str:
    """
    Main entry point for design system generation.

    Args:
        query: Search query (e.g., "SaaS dashboard", "e-commerce luxury")
        project_name: Optional project name for output header
        output_format: "ascii" (default) or "markdown"
        persist: If True, save design system to design-system/ folder
        page: Optional page name for page-specific override file
        output_dir: Optional output directory (defaults to current working directory)
        surface: "saas" (default) and "desktop" leave out the landing-page pattern, style and key effects; "lp" keeps them
        lang: Optional language; "ja" limits the font pairing to rows with a Japanese family

    Returns:
        Formatted design system string
    """
    generator = DesignSystemGenerator()
    design_system = generator.generate(query, project_name, surface, lang)

    # Persist to files if requested
    if persist:
        persist_design_system(design_system, page, output_dir, query)

    if output_format == "markdown":
        return format_markdown(design_system, palette_rows, _checks_line)
    return format_ascii_box(design_system, palette_rows, _checks_line)


# ============ PERSISTENCE FUNCTIONS ============
def persist_design_system(
    design_system: dict,
    page: str = None,
    output_dir: str = None,
    page_query: str = None,
) -> dict:
    """
    Persist design system to design-system/<project>/ folder using Master + Overrides pattern.

    Args:
        design_system: The generated design system dictionary
        page: Optional page name for page-specific override file
        output_dir: Optional output directory (defaults to current working directory)
        page_query: Optional query string for intelligent page override generation

    Returns:
        dict with created file paths and status
    """
    base_dir = Path(output_dir) if output_dir else Path.cwd()

    # Use project name for project-specific folder. Coalesce falsy values
    # (missing key, explicit None, or "") so the .lower() below can't crash.
    project_name = design_system.get("project_name") or "default"
    project_slug = project_name.lower().replace(" ", "-")

    design_system_dir = base_dir / "design-system" / project_slug
    pages_dir = design_system_dir / "pages"

    created_files = []

    # Create directories
    design_system_dir.mkdir(parents=True, exist_ok=True)
    pages_dir.mkdir(parents=True, exist_ok=True)

    master_file = design_system_dir / "MASTER.md"

    # Generate and write MASTER.md
    master_content = format_master_md(design_system, palette_rows, _checks_line)
    with open(master_file, "w", encoding="utf-8") as f:
        f.write(master_content)
    created_files.append(str(master_file))

    # If page is specified, create page override file with intelligent content
    if page:
        page_file = pages_dir / f"{page.lower().replace(' ', '-')}.md"
        page_content = format_page_override_md(design_system, page, page_query)
        with open(page_file, "w", encoding="utf-8") as f:
            f.write(page_content)
        created_files.append(str(page_file))

    return {
        "status": "success",
        "design_system_dir": str(design_system_dir),
        "created_files": created_files,
    }


# ============ CLI SUPPORT ============
if __name__ == "__main__":
    sys.stdout.reconfigure(
        encoding="utf-8"
    )  # a cp932 or cp1252 console cannot print Japanese
    sys.stderr.reconfigure(encoding="utf-8")
    import argparse

    parser = argparse.ArgumentParser(description="Generate Design System")
    parser.add_argument("query", help="Search query (e.g., 'SaaS dashboard')")
    parser.add_argument(
        "--project-name", "-p", type=str, default=None, help="Project name"
    )
    parser.add_argument(
        "--format",
        "-f",
        choices=["ascii", "markdown"],
        default="ascii",
        help="Output format",
    )

    args = parser.parse_args()

    result = generate_design_system(args.query, args.project_name, args.format)
    print(result)
