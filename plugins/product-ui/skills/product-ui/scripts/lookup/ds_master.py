# Modified from ui-ux-pro-max-skill (MIT, Next Level Builder); licence: ../../data/LICENSE.ui-ux-pro-max.txt
"""MASTER.md: the global rules, the component specs, the anti-patterns and the checklist; and the rules of a page override file."""

from datetime import datetime


def format_master_md(design_system: dict, palette_rows, checks_line) -> str:
    """Format design system as MASTER.md with hierarchical override logic."""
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

    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    lines = []

    # Logic header
    lines.append("# Design System Master File")
    lines.append("")
    lines.append(
        "> **STARTING POINT:** This file is lookup output for product-ui Step 1, which converts it into"
    )
    lines.append(
        "> `tokens.json` under `references/tokens-format.md` and `references/ban-list.md`. Colours become"
    )
    lines.append(
        "> `oklch()` values, fonts are checked against the ban list, and the components read `theme.css`."
    )
    lines.append(
        "> A page file in `pages/` beside this one records where that page departs from this file."
    )
    lines.append("")
    lines.append("---")
    lines.append("")
    lines.append(f"**Project:** {project}")
    lines.append(f"**Generated:** {timestamp}")
    lines.append(f"**Category:** {design_system.get('category', 'General')}")
    lines.append("")
    lines.append("---")
    lines.append("")

    # Global Rules section
    lines.append("## Global Rules")
    lines.append("")

    # Color Palette
    lines.append("### Color Palette")
    lines.append("")
    lines.append("| Role | Value | tokens.json key |")
    lines.append("|------|-------|-----------------|")
    for row in palette_rows(colors):
        lines.append(
            f"| {row['label']} | `{row['value']}` | `{row['shown_key']}`{(' — ' + row['note']) if row['note'] else ''} |"
        )
    lines.append("")
    if colors.get("notes"):
        lines.append(f"**Color Notes:** {colors.get('notes', '')}")
        lines.append("")

    master_typography(lines, typography)

    master_buttons(lines)

    master_cards_inputs_modals(lines)

    master_style_and_pattern(lp, lines, style, effects, pattern, checks_line)

    master_anti_patterns_and_checklist(lines, anti_patterns)

    return "\n".join(lines)


def master_typography(lines, typography):
    """Append the typography section to lines."""
    # Typography
    lines.append("### Typography")
    lines.append("")
    lines.append(
        f"- **Heading Font:** {typography.get('heading') or 'no match; choose one in Step 1'}"
    )
    lines.append(
        f"- **Body Font:** {typography.get('body') or 'no match; choose one in Step 1'}"
    )
    if typography.get("mood"):
        lines.append(f"- **Mood:** {typography.get('mood', '')}")
    if typography.get("google_fonts_url"):
        lines.append(
            f"- **Google Fonts:** [{typography.get('heading', '')} + {typography.get('body', '')}]({typography.get('google_fonts_url', '')})"
        )
    lines.append("")
    if typography.get("css_import"):
        lines.append("**CSS Import:**")
        lines.append("```css")
        lines.append(typography.get("css_import", ""))
        lines.append("```")
        lines.append("")

    lines.append(
        "Spacing, radius, shadow and motion values come from `theme.css`, generated from `tokens.json`; the component CSS below refers to its variables."
    )
    lines.append("")


def master_buttons(lines):
    """Append the component specs heading and the specs of buttons to lines."""
    # Component Specs section
    lines.append("---")
    lines.append("")
    lines.append("## Component Specs")
    lines.append("")

    # Buttons
    lines.append("### Buttons")
    lines.append("")
    lines.append("```css")
    lines.append("/* Primary Button */")
    lines.append(".btn-primary {")
    lines.append("  background: var(--color-primary);")
    lines.append("  color: var(--color-primary-foreground);")
    lines.append("  padding: calc(var(--spacing) * 3) calc(var(--spacing) * 6);")
    lines.append("  border-radius: var(--radius-sm);")
    lines.append("  font-weight: 600;")
    lines.append(
        "  transition: opacity var(--duration-base) var(--ease-standard), transform var(--duration-base) var(--ease-standard);"
    )
    lines.append("  cursor: pointer;")
    lines.append("}")
    lines.append("")
    lines.append(".btn-primary:hover {")
    lines.append("  opacity: 0.9;")
    lines.append("  transform: translateY(-1px);")
    lines.append("}")
    lines.append("")
    lines.append("/* Secondary Button */")
    lines.append(".btn-secondary {")
    lines.append(f"  background: transparent;")
    lines.append("  color: var(--color-primary);")
    lines.append("  border: 2px solid var(--color-primary);")
    lines.append("  padding: calc(var(--spacing) * 3) calc(var(--spacing) * 6);")
    lines.append("  border-radius: var(--radius-sm);")
    lines.append("  font-weight: 600;")
    lines.append(
        "  transition: background-color var(--duration-base) var(--ease-standard), color var(--duration-base) var(--ease-standard);"
    )
    lines.append("  cursor: pointer;")
    lines.append("}")
    lines.append("```")
    lines.append("")


def master_cards_inputs_modals(lines):
    """Append the specs of cards, inputs and modals to lines."""
    # Cards
    lines.append("### Cards")
    lines.append("")
    lines.append("```css")
    lines.append(".card {")
    lines.append("  background: var(--color-background);")
    lines.append("  border-radius: var(--radius-md);")
    lines.append("  padding: calc(var(--spacing) * 6);")
    lines.append("  box-shadow: var(--shadow-md);")
    lines.append(
        "  transition: box-shadow var(--duration-base) var(--ease-standard), transform var(--duration-base) var(--ease-standard);"
    )
    lines.append("  cursor: pointer;")
    lines.append("}")
    lines.append("")
    lines.append(".card:hover {")
    lines.append("  box-shadow: var(--shadow-lg);")
    lines.append("  transform: translateY(-2px);")
    lines.append("}")
    lines.append("```")
    lines.append("")

    # Inputs
    lines.append("### Inputs")
    lines.append("")
    lines.append("```css")
    lines.append(".input {")
    lines.append("  padding: calc(var(--spacing) * 3) calc(var(--spacing) * 4);")
    lines.append("  border: 1px solid var(--color-border);")
    lines.append("  border-radius: var(--radius-sm);")
    lines.append("  font-size: 16px;")
    lines.append(
        "  transition: border-color var(--duration-base) var(--ease-standard);"
    )
    lines.append("}")
    lines.append("")
    lines.append(".input:focus {")
    lines.append("  border-color: var(--color-primary);")
    lines.append("  outline: none;")
    lines.append(
        "  box-shadow: 0 0 0 3px color-mix(in oklch, var(--color-primary) 20%, transparent);"
    )
    lines.append("}")
    lines.append("```")
    lines.append("")

    # Modals
    lines.append("### Modals")
    lines.append("")
    lines.append("```css")
    lines.append(".modal-overlay {")
    lines.append("  background: oklch(0% 0 0 / 0.5);")
    lines.append("  backdrop-filter: blur(4px);")
    lines.append("}")
    lines.append("")
    lines.append(".modal {")
    lines.append("  background: var(--color-background);")
    lines.append("  border-radius: var(--radius-lg);")
    lines.append("  padding: calc(var(--spacing) * 8);")
    lines.append("  box-shadow: var(--shadow-lg);")
    lines.append("  max-width: 500px;")
    lines.append("  width: 90%;")
    lines.append("}")
    lines.append("```")
    lines.append("")


def master_style_and_pattern(lp, lines, style, effects, pattern, checks_line):
    """Append the style, its effects and the landing pattern to lines, on a landing page."""
    if lp:
        # Style section
        lines.append("---")
        lines.append("")
        lines.append("## Style Guidelines")
        lines.append("")
        lines.append(f"**Style:** {style.get('name', 'Minimalism')}")
        lines.append("")
        if style.get("keywords"):
            lines.append(f"**Keywords:** {style.get('keywords', '')}")
            lines.append("")
        if style.get("best_for"):
            lines.append(f"**Best For:** {style.get('best_for', '')}")
            lines.append("")
        if effects:
            lines.append(f"**Key Effects:** {effects}")
            if checks_line(effects):
                lines.append(f"**Checks:** {checks_line(effects)}")
            lines.append("")

        # Layout Pattern
        lines.append("### Page Pattern")
        lines.append("")
        lines.append(f"**Pattern Name:** {pattern.get('name', '')}")
        lines.append("")
        if pattern.get("conversion"):
            lines.append(f"- **Conversion Strategy:** {pattern.get('conversion', '')}")
        if pattern.get("cta_placement"):
            lines.append(f"- **CTA Placement:** {pattern.get('cta_placement', '')}")
        lines.append(f"- **Section Order:** {pattern.get('sections', '')}")
        lines.append("")


def master_anti_patterns_and_checklist(lines, anti_patterns):
    """Append the anti-patterns and the pre-delivery checklist to lines."""
    # Anti-Patterns section
    lines.append("---")
    lines.append("")
    lines.append("## Anti-Patterns (Do NOT Use)")
    lines.append("")
    if anti_patterns:
        anti_list = [a.strip() for a in anti_patterns.split("+")]
        for anti in anti_list:
            if anti:
                lines.append(f"- ❌ {anti}")
    lines.append("")
    lines.append("### Additional Forbidden Patterns")
    lines.append("")
    lines.append(
        "- ❌ **Emojis as icons** — Use SVG icons (Heroicons, Lucide, Simple Icons)"
    )
    lines.append(
        "- ❌ **Missing cursor:pointer** — All clickable elements must have cursor:pointer"
    )
    lines.append(
        "- ❌ **Layout-shifting hovers** — Avoid scale transforms that shift layout"
    )
    lines.append("- ❌ **Low contrast text** — Maintain 4.5:1 minimum contrast ratio")
    lines.append("- ❌ **Instant state changes** — Always use transitions (150-300ms)")
    lines.append(
        "- ❌ **Invisible focus states** — Focus states must be visible for a11y"
    )
    lines.append("")

    # Pre-Delivery Checklist
    lines.append("---")
    lines.append("")
    lines.append("## Pre-Delivery Checklist")
    lines.append("")
    lines.append("Before delivering any UI code, verify:")
    lines.append("")
    lines.append("- [ ] No emojis used as icons (use SVG instead)")
    lines.append("- [ ] All icons from consistent icon set (Heroicons/Lucide)")
    lines.append("- [ ] `cursor-pointer` on all clickable elements")
    lines.append("- [ ] Hover states with smooth transitions (150-300ms)")
    lines.append("- [ ] Light mode: text contrast 4.5:1 minimum")
    lines.append("- [ ] Focus states visible for keyboard navigation")
    lines.append("- [ ] `prefers-reduced-motion` respected")
    lines.append("- [ ] Responsive: 375px, 768px, 1024px, 1440px")
    lines.append("- [ ] No content hidden behind fixed navbars")
    lines.append("- [ ] No horizontal scroll on mobile")
    lines.append("")


def page_layout_rules(lines, page_overrides):
    """Append the layout, spacing, typography and colour overrides to lines."""
    # Layout Overrides
    lines.append("### Layout Overrides")
    lines.append("")
    layout = page_overrides.get("layout", {})
    if layout:
        for key, value in layout.items():
            lines.append(f"- **{key}:** {value}")
    else:
        lines.append("- No overrides — use Master layout")
    lines.append("")

    # Spacing Overrides
    lines.append("### Spacing Overrides")
    lines.append("")
    spacing = page_overrides.get("spacing", {})
    if spacing:
        for key, value in spacing.items():
            lines.append(f"- **{key}:** {value}")
    else:
        lines.append("- No overrides — use Master spacing")
    lines.append("")

    # Typography Overrides
    lines.append("### Typography Overrides")
    lines.append("")
    typography = page_overrides.get("typography", {})
    if typography:
        for key, value in typography.items():
            lines.append(f"- **{key}:** {value}")
    else:
        lines.append("- No overrides — use Master typography")
    lines.append("")

    # Color Overrides
    lines.append("### Color Overrides")
    lines.append("")
    colors = page_overrides.get("colors", {})
    if colors:
        for key, value in colors.items():
            lines.append(f"- **{key}:** {value}")
    else:
        lines.append("- No overrides — use Master colors")
    lines.append("")


def page_component_rules(lines, page_overrides):
    """Append the component overrides, the page's own components and the recommendations to lines."""
    # Component Overrides
    lines.append("### Component Overrides")
    lines.append("")
    components = page_overrides.get("components", [])
    if components:
        for comp in components:
            lines.append(f"- {comp}")
    else:
        lines.append("- No overrides — use Master component specs")
    lines.append("")

    # Page-Specific Components
    lines.append("---")
    lines.append("")
    lines.append("## Page-Specific Components")
    lines.append("")
    unique_components = page_overrides.get("unique_components", [])
    if unique_components:
        for comp in unique_components:
            lines.append(f"- {comp}")
    else:
        lines.append("- No unique components for this page")
    lines.append("")

    # Recommendations
    lines.append("---")
    lines.append("")
    lines.append("## Recommendations")
    lines.append("")
    recommendations = page_overrides.get("recommendations", [])
    if recommendations:
        for rec in recommendations:
            lines.append(f"- {rec}")
    lines.append("")
