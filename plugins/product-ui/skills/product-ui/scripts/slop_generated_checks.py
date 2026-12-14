"""The checks of bounces, blinks, rasters, shadows, images and the theme's scales."""

import os
import re

from slop_corners import STYLE_ATTR
from slop_css import (
    BEZIER,
    decl_scope,
    keyframes_only_pulse,
    parse_decls,
    px_length,
    split_top,
    spread,
)
from slop_files import balanced_end, line_of, safe_float, strip_comments
from slop_generated_patterns import (
    BG_DECL,
    BG_SIZE_PX,
    BOUNCE_ANIM,
    CURSOR_GLYPH,
    FONT_JS,
    FONT_SIZE_DECL,
    FONT_SIZE_JS,
    FONT_SIZE_LITERAL,
    FONT_STACK,
    GENERIC_FONTS,
    GRID_BLOCK,
    HAIRLINE,
    HAIRLINE_INVERTED,
    IMG_TAG,
    RADIUS_JS,
    REPEATING,
    SHADOW_PROP,
    SHORTHAND_PX,
    TW_BOUNCE,
    TW_FONT_SIZE,
    TW_SHADOW,
    dark_page,
    repeating_gradient_repeats,
    shadow_layers,
)
from slop_markup import class_tokens, read_tag
from slop_patterns import MONOSPACE_HINTS, RADIUS_DECL
from slop_shapes import image_source_missing, wash_alphas


def check_blinking_glyphs(tags, blink_classes, direct_text, rep, rel, at):
    """S22 on a one-character text whose class blinks."""
    for offset, name, attrs in tags:
        if name == "@apply" or not blink_classes & set(class_tokens(attrs)):
            continue
        _, text = direct_text(offset, name)
        if len(text) == 1 and CURSOR_GLYPH.fullmatch(text):
            rep.add(
                "WARN",
                "S22",
                rel,
                at(offset),
                f"{text!r} blinks like a text cursor; real fields draw their own caret",
            )


def check_bounce(body, keyframes, rep, rel, at):
    """S21 on one file."""
    for m in TW_BOUNCE.finditer(body):
        rep.add(
            "WARN",
            "S21",
            rel,
            at(m.start()),
            "animate-bounce; use exponential ease-out instead",
        )
    for m in BOUNCE_ANIM.finditer(body):
        for token in re.split(r"[,\s]+", m.group(1)):
            if re.search(
                r"bounce|elastic|wobble|jiggle|spring", token, re.IGNORECASE
            ) and not (token in keyframes and keyframes_only_pulse(keyframes[token])):
                rep.add(
                    "WARN",
                    "S21",
                    rel,
                    at(m.start()),
                    f"animation {token!r} reads as a bounce; real objects decelerate smoothly, "
                    "so use exponential ease-out",
                )
                break
    for m in BEZIER.finditer(body):
        values = [safe_float(g) for g in m.groups()]
        if None in values or -0.1 <= values[1] <= 1.1 and -0.1 <= values[3] <= 1.1:
            continue
        before = body[: m.start()]
        custom = re.search(
            r"(--[\w-]+)\s*:\s*$", before[max(before.rfind(c) for c in ";{}") + 1 :]
        )
        if custom and not re.search(
            r"var\(\s*" + re.escape(custom.group(1)) + r"\s*[,)]", body
        ):
            continue  # a custom property nothing reads moves nothing
        rep.add(
            "WARN",
            "S21",
            rel,
            at(m.start()),
            f"{m.group(0)} overshoots its end value; use exponential ease-out instead",
        )


def check_washed_rasters(body, rep, rel, at):
    """S24 on one file."""
    # S24 - a raster under a near-opaque gradient wash.
    for m in BG_DECL.finditer(body):
        value = m.group(1)
        first_url = value.lower().find("url(")
        if first_url < 0 or "gradient(" not in value.lower():
            continue
        if re.search(
            r"(?:background|mix)-blend-mode\s*:\s*(?!normal)\S",
            decl_scope(body, m.start()),
            re.IGNORECASE,
        ):
            continue
        for g in re.finditer(
            r"(?:linear|radial|conic)-gradient\([^()]*(?:\([^()]*\)[^()]*)*\)",
            value[:first_url],
            re.IGNORECASE,
        ):
            alphas = wash_alphas(g.group(0))
            if alphas and all(a >= 0.9 for a in alphas):
                if rep.add(
                    "WARN",
                    "S24",
                    rel,
                    at(m.start()),
                    "background image under a near-opaque gradient wash; the page shows the wash, "
                    "so the image ships unseen",
                ):
                    break


def check_shadows(body, rep, rel, at):
    """S25 and S26 on one file."""
    # S25 hard offset shadow, S26 coloured glow.
    shadows = [
        (m.start(), m.group(1).lower(), m.group(2)) for m in SHADOW_PROP.finditer(body)
    ]
    shadows += [
        (m.start(), "box-shadow", m.group(1).replace("_", " "))
        for m in TW_SHADOW.finditer(body)
    ]
    glow_dark = None
    for index, prop, value in shadows:
        layers = shadow_layers(value)
        if prop == "box-shadow" and any(
            not inset
            and rgba[3] > 0.1
            and blur == 0
            and spread_px >= 0
            and max(abs(x), abs(y)) >= 4
            for x, y, blur, spread_px, rgba, inset in layers
        ):
            rep.add(
                "WARN",
                "S25",
                rel,
                at(index),
                f"box-shadow {value.strip()!r}: hard offset with no blur; keep it only for a deliberate "
                "neobrutalist direction",
            )
        for x, y, blur, spread_px, rgba, inset in layers:
            if (
                spread(rgba) < 30
                or blur <= 4
                or blur * rgba[3] < 3.0
                or blur / 2 + spread_px <= 0
            ):
                continue
            if glow_dark is None:
                glow_dark = dark_page(body)
            if (x == 0 and y == 0) or glow_dark:
                if rep.add(
                    "WARN",
                    "S26",
                    rel,
                    at(index),
                    f"{prop} {value.strip()!r}: a coloured glow; use a neutral shadow or none",
                ):
                    break


def check_images_and_backgrounds(body, path, rep, rel, at):
    """S30, S31 and S32 on one file."""
    # S30 - an <img> with no source.
    for m in IMG_TAG.finditer(body):
        parsed = read_tag(body, m.end())
        if parsed and image_source_missing(parsed[1], path):
            rep.add(
                "WARN",
                "S30",
                rel,
                at(m.start()),
                "<img> has no src, or an empty or placeholder one; use a real image or remove the tag",
            )

    # S31 - repeating-gradient stripes. A suppressed finding leaves the scan running.
    for m in REPEATING.finditer(body):
        end = balanced_end(body, m.end() - 1)
        if end > 0 and repeating_gradient_repeats(
            body[m.end() : end - 1], m.group(1).lower() == "radial"
        ):
            if rep.add(
                "WARN",
                "S31",
                rel,
                at(m.start()),
                "repeating-gradient stripes as surface decoration; use a deliberate texture or a plain surface",
            ):
                break

    # S32 - a two-axis grid-line background.
    for block in GRID_BLOCK.finditer(body):
        inner = block.group(1) or block.group(2) or block.group(3) or ""
        values = [
            d.group(1)
            for d in re.finditer(
                r"(?<![\w-])background(?:-image)?\s*:\s*([^;{}\"']*)",
                inner,
                re.IGNORECASE,
            )
        ]
        hairlines = sum(
            len(HAIRLINE.findall(v)) + len(HAIRLINE_INVERTED.findall(v)) for v in values
        )
        if hairlines >= 2 and (
            BG_SIZE_PX.search(inner) or SHORTHAND_PX.search(";".join(values))
        ):
            if rep.add(
                "WARN",
                "S32",
                rel,
                at(block.start()),
                "two-axis grid-line gradient background; reserve grids for a real canvas, map or chart",
            ):
                break


def theme_scales(theme_path):
    """Font families, radii (px) and font sizes (px) the theme declares as --font-*, --radius-* and --text-*."""
    scales = {"fonts": set(), "radii": set(), "sizes": set()}
    if not theme_path or not os.path.isfile(theme_path):
        return scales
    with open(theme_path, encoding="utf-8", errors="replace") as handle:
        text = strip_comments(handle.read())
    for value in re.findall(r"--font-[\w-]+\s*:\s*([^;]+);", text):
        for family in split_top(value):
            family = family.strip().strip("'\"").lower()
            if family and not family.startswith("var(") and family != "initial":
                scales["fonts"].add(family)
    for key, pattern in (
        ("radii", r"--radius-[\w-]+\s*:\s*([^;]+);"),
        ("sizes", r"--text-[a-z0-9]+\s*:\s*([^;]+);"),
    ):
        for value in re.findall(pattern, text):
            px = px_length(value)
            if px is not None:
                scales[key].add(px)
    return scales


def check_theme_scales(rel, body, rep, scales):
    """S33-S35: fonts, radii and font sizes outside the scales the theme declares."""
    if scales["fonts"]:
        for m in list(FONT_STACK.finditer(body)) + list(FONT_JS.finditer(body)):
            stack = m.group(1)
            if re.search(r"[$`{}]|var\(", stack):
                continue
            primary = next(
                (
                    f.strip().strip("'\"")
                    for f in stack.split(",")
                    if f.strip().strip("'\"").lower() not in GENERIC_FONTS
                ),
                "",
            )
            low = primary.lower()
            if (
                primary
                and low not in scales["fonts"]
                and not any(h in low for h in MONOSPACE_HINTS)
            ):
                rep.add(
                    "WARN",
                    "S33",
                    rel,
                    line_of(body, m.start()),
                    f"font {primary!r} is outside the theme's --font-* tokens; use a token font or add the face to the theme",
                )
    check_radius_scale(scales, body, rep, rel)
    check_size_scale(scales, body, rep, rel)


def check_radius_scale(scales, body, rep, rel):
    """S34 on radii outside the theme's scale."""
    if scales["radii"]:
        has_pill = any(r >= 99 for r in scales["radii"])
        for m in list(RADIUS_DECL.finditer(body)) + list(RADIUS_JS.finditer(body)):
            off = []
            for token in re.split(
                r"[\s/]+",
                re.sub(r"\s*!important\s*$", "", m.group(1), flags=re.IGNORECASE)
                .strip()
                .lower(),
            ):
                if (
                    not token
                    or re.search(r"[()%]", token)
                    or token in ("0", "none", "initial", "inherit")
                ):
                    continue
                px = px_length(token)
                if (
                    px is None
                    or px <= 0.5
                    or (has_pill and px >= 99)
                    or any(abs(r - px) <= 0.5 for r in scales["radii"])
                ):
                    continue
                if token not in off:
                    off.append(token)
            # One finding per declaration: a shorthand repeats its corners.
            if off:
                rep.add(
                    "WARN",
                    "S34",
                    rel,
                    line_of(body, m.start()),
                    f"border-radius {', '.join(off)} is outside the theme's --radius-* tokens; use a token radius",
                )


def check_size_scale(scales, body, rep, rel):
    """S35 on font sizes outside the theme's scale."""
    if scales["sizes"]:
        for m in (
            list(FONT_SIZE_DECL.finditer(body))
            + list(FONT_SIZE_JS.finditer(body))
            + list(TW_FONT_SIZE.finditer(body))
        ):
            value = re.sub(r"\s*!important\s*$", "", m.group(1).strip().lower())
            clamp = re.fullmatch(r"clamp\((.*)\)", value)
            args = split_top(clamp.group(1)) if clamp else []
            off = []
            for token in [args[0], args[2]] if len(args) == 3 else [value]:
                px = (
                    px_length(token)
                    if FONT_SIZE_LITERAL.fullmatch(token.strip())
                    else None
                )
                if (
                    px
                    and px > 0
                    and not any(abs(s - px) <= 0.5 for s in scales["sizes"])
                ):
                    off.append(token.strip())
            # One finding per declaration: both ends of a clamp() can be off the ramp.
            if off:
                rep.add(
                    "WARN",
                    "S35",
                    rel,
                    line_of(body, m.start()),
                    f"font size {', '.join(off)} is off the theme's --text-* ramp; use a ramp step",
                )


TW_TEXT_PX = {
    "xs": 12,
    "sm": 14,
    "base": 16,
    "lg": 18,
    "xl": 20,
    "2xl": 24,
    "3xl": 30,
    "4xl": 36,
    "5xl": 48,
    "6xl": 60,
    "7xl": 72,
    "8xl": 96,
    "9xl": 128,
}


TW_TEXT_SIZE = re.compile(r"(?<![\w-])text-(xs|sm|base|lg|xl|[2-9]xl)(?![\w-])")


def scope_decls(body, idx):
    """Declarations around idx: the rule block, or the style attribute of the tag that holds it."""
    scope = decl_scope(body, idx)
    if scope.startswith("<"):
        found = STYLE_ATTR.search(scope)
        scope = (found.group(1) or found.group(2) or "") if found else ""
    return parse_decls(scope)
