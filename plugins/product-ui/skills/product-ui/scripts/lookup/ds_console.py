# Modified from ui-ux-pro-max-skill (MIT, Next Level Builder); licence: ../../data/LICENSE.ui-ux-pro-max.txt
"""The recommendation entries, the desktop query words, and the design system printed as a box with ANSI swatches or as markdown."""

import os

DESKTOP_QUERY_WORDS = "productivity editor document tool"


# ============ DESIGN SYSTEM GENERATOR ============
def style_entry(best_style: dict, style_effects: str) -> dict:
    """The style of a recommendation, from the best style row."""
    return {
        "name": best_style.get("Style Category", "Minimalism"),
        "type": best_style.get("Type", "General"),
        "effects": style_effects,
        "keywords": best_style.get("Keywords", ""),
        "best_for": best_style.get("Best For", ""),
        "performance": best_style.get("Performance", ""),
        "accessibility": best_style.get("Accessibility", ""),
        "light_mode": best_style.get("Light Mode ✓", ""),
        "dark_mode": best_style.get("Dark Mode ✓", ""),
    }


def colors_entry(best_color: dict) -> dict:
    """The colours of a recommendation, from the best palette row, with the defaults where it has none."""
    return {
        "primary": best_color.get("Primary", "#2563EB"),
        "on_primary": best_color.get("On Primary", ""),
        "secondary": best_color.get("Secondary", "#3B82F6"),
        "accent": best_color.get("Accent", "#F97316"),
        "background": best_color.get("Background", "#F8FAFC"),
        "foreground": best_color.get("Foreground", "#1E293B"),
        "muted": best_color.get("Muted", ""),
        "border": best_color.get("Border", ""),
        "destructive": best_color.get("Destructive", ""),
        "ring": best_color.get("Ring", ""),
        "notes": best_color.get("Notes", ""),
        # Keep legacy keys for backward compat in MASTER.md
        "cta": best_color.get("Accent", "#F97316"),
        "text": best_color.get("Foreground", "#1E293B"),
    }


# ============ OUTPUT FORMATTERS ============
BOX_WIDTH = 90  # Wider box for more content


def hex_to_ansi(hex_color: str) -> str:
    """Convert hex color to ANSI True Color swatch (██) with fallback."""
    if not hex_color or not hex_color.startswith("#"):
        return ""
    colorterm = os.environ.get("COLORTERM", "")
    if colorterm not in ("truecolor", "24bit"):
        return ""
    hex_color = hex_color.lstrip("#")
    if len(hex_color) != 6:
        return ""
    r, g, b = int(hex_color[0:2], 16), int(hex_color[2:4], 16), int(hex_color[4:6], 16)
    return f"\033[38;2;{r};{g};{b}m██\033[0m "


def ansi_ljust(s: str, width: int) -> str:
    """Like str.ljust but accounts for zero-width ANSI escape sequences."""
    import re

    visible_len = len(re.sub(r"\033\[[0-9;]*m", "", s))
    pad = width - visible_len
    return s + (" " * max(0, pad))


def section_header(name: str, width: int) -> str:
    """Create a Unicode section separator: ├─── NAME ───...┤"""
    label = f"─── {name} "
    fill = "─" * (width - len(label) - 1)
    return f"├{label}{fill}┤"


def wrap_text(text: str, prefix: str, width: int) -> list:
    """Wrap long text into multiple lines."""
    if not text:
        return []
    words = text.split()
    lines = []
    current_line = prefix
    for word in words:
        if len(current_line) + len(word) + 1 <= width - 2:
            current_line += (" " if current_line != prefix else "") + word
        else:
            if current_line != prefix:
                lines.append(current_line)
            current_line = prefix + word
    if current_line != prefix:
        lines.append(current_line)
    return lines


def format_ascii_box(design_system: dict, palette_rows, checks_line) -> str:
    """Format design system as Unicode box with ANSI color swatches."""
    project = design_system.get("project_name", "PROJECT")
    pattern = design_system.get("pattern", {})
    style = design_system.get("style", {})
    colors = design_system.get("colors", {})
    typography = design_system.get("typography", {})
    effects = design_system.get("key_effects", "")
    anti_patterns = design_system.get("anti_patterns", "")
    lp = design_system.get("surface") not in (
        "saas",
        "desktop",
    )  # an application surface leaves out the landing-page pattern, style and effects

    # Build sections from pattern
    sections = pattern.get("sections", "").split(">")
    sections = [s.strip() for s in sections if s.strip()]

    # Build output lines
    lines = []
    w = BOX_WIDTH - 1

    # Header with double-line box
    lines.append("╔" + "═" * w + "╗")
    lines.append(
        ansi_ljust(f"║  TARGET: {project} - RECOMMENDED DESIGN SYSTEM", BOX_WIDTH) + "║"
    )
    lines.append("╚" + "═" * w + "╝")
    lines.append("┌" + "─" * w + "┐")
    if not lp:
        lines.append(
            f"│  Category: {design_system.get('category', '')}".ljust(BOX_WIDTH) + "│"
        )

    box_pattern_and_style(lp, lines, pattern, sections, style)

    box_colours(lines, colors, palette_rows)
    box_typography(lines, typography)
    box_effects_and_checklist(effects, lp, lines, anti_patterns, checks_line)

    lines.append("└" + "─" * w + "┘")

    return "\n".join(lines)


def box_pattern_and_style(lp, lines, pattern, sections, style):
    """Append the landing pattern and the style sections to lines."""
    if lp:
        # Pattern section
        lines.append(section_header("PATTERN", BOX_WIDTH + 1))
        lines.append(f"│  Name: {pattern.get('name', '')}".ljust(BOX_WIDTH) + "│")
        if pattern.get("conversion"):
            lines.append(
                f"│     Conversion: {pattern.get('conversion', '')}".ljust(BOX_WIDTH)
                + "│"
            )
        if pattern.get("cta_placement"):
            lines.append(
                f"│     CTA: {pattern.get('cta_placement', '')}".ljust(BOX_WIDTH) + "│"
            )
        lines.append("│     Sections:".ljust(BOX_WIDTH) + "│")
        for i, section in enumerate(sections, 1):
            lines.append(f"│       {i}. {section}".ljust(BOX_WIDTH) + "│")

        # Style section
        lines.append(section_header("STYLE", BOX_WIDTH + 1))
        lines.append(f"│  Name: {style.get('name', '')}".ljust(BOX_WIDTH) + "│")
        light = style.get("light_mode", "")
        dark = style.get("dark_mode", "")
        if light or dark:
            lines.append(
                f"│     Mode Support: Light {light}  Dark {dark}".ljust(BOX_WIDTH) + "│"
            )
        if style.get("keywords"):
            for line in wrap_text(
                f"Keywords: {style.get('keywords', '')}", "│     ", BOX_WIDTH
            ):
                lines.append(line.ljust(BOX_WIDTH) + "│")
        if style.get("best_for"):
            for line in wrap_text(
                f"Best For: {style.get('best_for', '')}", "│     ", BOX_WIDTH
            ):
                lines.append(line.ljust(BOX_WIDTH) + "│")
        if style.get("performance") or style.get("accessibility"):
            perf_a11y = f"Performance: {style.get('performance', '')} | Accessibility: {style.get('accessibility', '')}"
            lines.append(f"│     {perf_a11y}".ljust(BOX_WIDTH) + "│")


def box_colours(lines, colors, palette_rows):
    """Append the colour rows with their ANSI swatches to lines."""
    # Colors section (extended palette with ANSI swatches)
    lines.append(section_header("COLORS", BOX_WIDTH + 1))
    for row in palette_rows(colors):
        swatch = hex_to_ansi(row["swatch"])
        content = f"│     {swatch}{row['label'] + ':':18s} {row['value']:26s} ({row['shown_key']})"
        lines.append(ansi_ljust(content, BOX_WIDTH) + "│")
        for line in (
            wrap_text(row["note"], "│       ", BOX_WIDTH) if row["note"] else []
        ):
            lines.append(line.ljust(BOX_WIDTH) + "│")
    if colors.get("notes"):
        for line in wrap_text(f"Notes: {colors.get('notes', '')}", "│     ", BOX_WIDTH):
            lines.append(line.ljust(BOX_WIDTH) + "│")


def box_typography(lines, typography):
    """Append the typography section to lines."""

    # Typography section
    lines.append(section_header("TYPOGRAPHY", BOX_WIDTH + 1))
    lines.append(
        f"│  {typography.get('heading', '')} / {typography.get('body', '')}".ljust(
            BOX_WIDTH
        )
        + "│"
    )
    if typography.get("mood"):
        for line in wrap_text(
            f"Mood: {typography.get('mood', '')}", "│     ", BOX_WIDTH
        ):
            lines.append(line.ljust(BOX_WIDTH) + "│")
    if typography.get("best_for"):
        for line in wrap_text(
            f"Best For: {typography.get('best_for', '')}", "│     ", BOX_WIDTH
        ):
            lines.append(line.ljust(BOX_WIDTH) + "│")
    if typography.get("google_fonts_url"):
        lines.append(
            f"│     Google Fonts: {typography.get('google_fonts_url', '')}".ljust(
                BOX_WIDTH
            )
            + "│"
        )
    if typography.get("css_import"):
        lines.append(
            f"│     CSS Import: {typography.get('css_import', '')[:70]}...".ljust(
                BOX_WIDTH
            )
            + "│"
        )


def box_effects_and_checklist(effects, lp, lines, anti_patterns, checks_line):
    """Append the key effects, the anti-patterns and the pre-delivery checklist to lines."""

    # Key Effects section
    if effects and lp:
        lines.append(section_header("KEY EFFECTS", BOX_WIDTH + 1))
        for line in wrap_text(effects, "│     ", BOX_WIDTH) + wrap_text(
            checks_line(effects), "│     ", BOX_WIDTH
        ):
            lines.append(line.ljust(BOX_WIDTH) + "│")

    # Anti-patterns section
    if anti_patterns:
        lines.append(section_header("AVOID", BOX_WIDTH + 1))
        for line in wrap_text(anti_patterns, "│     ", BOX_WIDTH):
            lines.append(line.ljust(BOX_WIDTH) + "│")

    # Pre-Delivery Checklist section
    lines.append(section_header("PRE-DELIVERY CHECKLIST", BOX_WIDTH + 1))
    checklist_items = [
        "[ ] No emojis as icons (use SVG: Heroicons/Lucide)",
        "[ ] cursor-pointer on all clickable elements",
        "[ ] Hover states with smooth transitions (150-300ms)",
        "[ ] Light mode: text contrast 4.5:1 minimum",
        "[ ] Focus states visible for keyboard nav",
        "[ ] prefers-reduced-motion respected",
        "[ ] Responsive: 375px, 768px, 1024px, 1440px",
    ]
    for item in checklist_items:
        lines.append(f"│     {item}".ljust(BOX_WIDTH) + "│")


def format_markdown(design_system: dict, palette_rows, checks_line) -> str:
    """Format design system as markdown."""
    project = design_system.get("project_name", "PROJECT")
    pattern = design_system.get("pattern", {})
    style = design_system.get("style", {})
    colors = design_system.get("colors", {})
    typography = design_system.get("typography", {})
    effects = design_system.get("key_effects", "")
    anti_patterns = design_system.get("anti_patterns", "")
    lp = design_system.get("surface") not in (
        "saas",
        "desktop",
    )  # an application surface leaves out the landing-page pattern, style and effects

    lines = []
    lines.append(f"## Design System: {project}")
    lines.append("")
    if not lp:
        lines.append(f"- **Category:** {design_system.get('category', '')}")
        lines.append("")

    markdown_pattern_and_style(lp, lines, pattern, style)

    # Colors section (extended palette)
    lines.append("### Colors")
    lines.append("| Role | Value | tokens.json key |")
    lines.append("|------|-------|-----------------|")
    for row in palette_rows(colors):
        lines.append(
            f"| {row['label']} | `{row['value']}` | `{row['shown_key']}`{(' — ' + row['note']) if row['note'] else ''} |"
        )
    if colors.get("notes"):
        lines.append(f"\n*Notes: {colors.get('notes', '')}*")
    lines.append("")

    # Typography section
    lines.append("### Typography")
    lines.append(f"- **Heading:** {typography.get('heading', '')}")
    lines.append(f"- **Body:** {typography.get('body', '')}")
    if typography.get("mood"):
        lines.append(f"- **Mood:** {typography.get('mood', '')}")
    if typography.get("best_for"):
        lines.append(f"- **Best For:** {typography.get('best_for', '')}")
    if typography.get("google_fonts_url"):
        lines.append(f"- **Google Fonts:** {typography.get('google_fonts_url', '')}")
    if typography.get("css_import"):
        lines.append(f"- **CSS Import:**")
        lines.append(f"```css")
        lines.append(f"{typography.get('css_import', '')}")
        lines.append(f"```")
    lines.append("")

    markdown_effects_and_checklist(effects, lp, lines, anti_patterns, checks_line)

    return "\n".join(lines)


def markdown_pattern_and_style(lp, lines, pattern, style):
    """Append the landing pattern and the style sections to lines."""
    if lp:
        # Pattern section
        lines.append("### Pattern")
        lines.append(f"- **Name:** {pattern.get('name', '')}")
        if pattern.get("conversion"):
            lines.append(f"- **Conversion Focus:** {pattern.get('conversion', '')}")
        if pattern.get("cta_placement"):
            lines.append(f"- **CTA Placement:** {pattern.get('cta_placement', '')}")
        if pattern.get("color_strategy"):
            lines.append(f"- **Color Strategy:** {pattern.get('color_strategy', '')}")
        lines.append(f"- **Sections:** {pattern.get('sections', '')}")
        lines.append("")

        # Style section
        lines.append("### Style")
        lines.append(f"- **Name:** {style.get('name', '')}")
        light = style.get("light_mode", "")
        dark = style.get("dark_mode", "")
        if light or dark:
            lines.append(f"- **Mode Support:** Light {light} | Dark {dark}")
        if style.get("keywords"):
            lines.append(f"- **Keywords:** {style.get('keywords', '')}")
        if style.get("best_for"):
            lines.append(f"- **Best For:** {style.get('best_for', '')}")
        if style.get("performance") or style.get("accessibility"):
            lines.append(
                f"- **Performance:** {style.get('performance', '')} | **Accessibility:** {style.get('accessibility', '')}"
            )
        lines.append("")


def markdown_effects_and_checklist(effects, lp, lines, anti_patterns, checks_line):
    """Append the key effects, the anti-patterns and the pre-delivery checklist to lines."""
    # Key Effects section
    if effects and lp:
        lines.append("### Key Effects")
        lines.append(f"{effects}")
        if checks_line(effects):
            lines.append("")
            lines.append(checks_line(effects))
        lines.append("")

    # Anti-patterns section
    if anti_patterns:
        lines.append("### Avoid (Anti-patterns)")
        newline_bullet = "\n- "
        lines.append(f"- {anti_patterns.replace(' + ', newline_bullet)}")
        lines.append("")

    # Pre-Delivery Checklist section
    lines.append("### Pre-Delivery Checklist")
    lines.append("- [ ] No emojis as icons (use SVG: Heroicons/Lucide)")
    lines.append("- [ ] cursor-pointer on all clickable elements")
    lines.append("- [ ] Hover states with smooth transitions (150-300ms)")
    lines.append("- [ ] Light mode: text contrast 4.5:1 minimum")
    lines.append("- [ ] Focus states visible for keyboard nav")
    lines.append("- [ ] prefers-reduced-motion respected")
    lines.append("- [ ] Responsive: 375px, 768px, 1024px, 1440px")
    lines.append("")
