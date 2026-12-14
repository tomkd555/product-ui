#!/usr/bin/env python3
"""product-ui: deterministic (non-LLM) slop checks over generated markup and styles.

Standard library only. Runs checks S1-S37 against the files an implementation step
produced. The source of record for these checks is references/slop-checklist.md;
change that file first when a check or a threshold changes.

Errors mean a value was used that the token set does not contain, or an
implementation is missing. Warnings mark tendencies, which is all the evidence
behind them supports.

CLI:
    python check_slop.py <path>... [--theme <theme.css>] [--json]

Each <path> may be a file or a directory. Without --theme, the script looks for
theme.css or tokens.css beneath the paths, then up to four directories above them.

A finding ruled on and kept is silenced from the file itself:
    product-ui: ignore S8 <reason>        the line before, or the same line
    product-ui: ignore-file S9 <reason>   anywhere in the file; S4-S7 for the run
A form with no reason is reported as S0 and silences nothing.

Exit codes: 0 = PASS (no errors; warnings are allowed), 1 = FAIL (one or more errors).
"""

import argparse
import json
import os
import re
import sys

from slop_css import block_end, parse_keyframes, rule_blocks, split_top  # noqa: E402
from slop_files import (  # noqa: E402
    Report,
    balanced_end,
    collect_files,
    find_theme,
    line_of,
    safe_float,
    strip_comments,
    theme_color_names,
    theme_colors,
)
from slop_generated_checks import (  # noqa: E402
    check_blinking_glyphs,
    check_bounce,
    check_images_and_backgrounds,
    check_shadows,
    check_theme_scales,
    check_washed_rasters,
    theme_scales,
)
from slop_generated_patterns import (  # noqa: E402
    CLIP_CURVE,
    CLIP_PATH,
    REDUCED_MOTION,
    SIGNED_NUM,
    infinite_animation_names,
)
from slop_markup import entry_form, nested_cards, open_tags, read_tag  # noqa: E402
from slop_patterns import FORM_LIB, RAW_BLOCK, STATE_SIGNALS  # noqa: E402
from slop_shapes import (  # noqa: E402
    SideAccents,
    check_infinite_animations,
    check_rounded_accent_css,
    polygon_is_zigzag,
    polygon_vertices,
    toggles_visibility,
)
from slop_style_checks import (  # noqa: E402
    check_colours,
    check_emoji_and_dashes,
    check_fonts,
    check_gradients,
    check_radii_and_shadows,
    check_totals,
)
from slop_template_checks import (  # noqa: E402
    check_pulsing_dots,
    check_radial_glows,
    check_template_tells,
    check_tracking,
)


def check_file(path, text, known_colors, rep, totals):
    rep.begin_file(text, path)
    body = strip_comments(text)
    rel = path

    check_colours(body, totals, rep, rel, path, known_colors)

    check_fonts(body, rel, rep, totals)

    check_gradients(body, path, rep, rel)

    check_radii_and_shadows(body, totals)

    check_emoji_and_dashes(body, rep, rel)

    # S10 - forms without state design.
    form = FORM_LIB.search(body)
    form_at = form.start() if form else entry_form(body)
    if form_at is not None and not any(sig in body for sig in STATE_SIGNALS):
        rep.add(
            "ERROR",
            "S10",
            rel,
            line_of(body, form_at),
            "form has no validation, error state or required marking",
        )

    check_template_tells(path, body, rep)
    check_generated_tells(path, body, rep, totals)

    # S11 - a card element inside a card element.
    if not path.endswith(".css"):
        markup = RAW_BLOCK.sub(lambda m: re.sub(r"[^\n]", " ", m.group(0)), body)
        for index, name, exact in nested_cards(markup, path):
            rep.add(
                "ERROR" if exact else "WARN",
                "S11",
                rel,
                line_of(markup, index),
                f"<{name}> opens inside another card; a box in a box asserts a second "
                "grouping around the same content, so drop the inner enclosure",
            )


# --- S19-S37: generated-UI tells ported from impeccable (Apache-2.0, pbakaus/impeccable @ df3a4abe) ---


# --- pulsing dot: impeccable collect_pulse_keyframes (foundation/src/css/scan.rs) ---


# --- S19 card gate: impeccable DeclaredCorners (core/src/checks/rules.rs) and SIDE_ACCENT_MIN_RADIUS_PX ---


# --- S26 / S27: a dark page (impeccable css_text_has_dark_root_bg, core/src/checks/css_scan.rs) ---


def polygon_is_rectilinear(points):
    """Every vertex shares its x or its y with the next: a notched rectangle, whatever the vertex count."""
    vertices = polygon_vertices(points)
    if not vertices or len(vertices) < 3:
        return False

    def key(coord):
        match = re.fullmatch(r"(-?[\d.]+)([a-z%]*)", coord.lower())
        return (
            "0"
            if match and safe_float(match.group(1)) == 0
            else coord.lower().replace(" ", "")
        )

    keyed = [(key(x), key(y)) for x, y in vertices]
    return all(
        keyed[i][0] == keyed[(i + 1) % len(keyed)][0]
        or keyed[i][1] == keyed[(i + 1) % len(keyed)][1]
        for i in range(len(keyed))
    )


def check_generated_tells(path, body, rep, totals):
    """S19-S37 over one file; sources in references/slop-checklist.md."""
    rel = path
    tags = list(open_tags(body))
    rules = list(rule_blocks(body))
    motion = [
        (m.start(), block_end(body, m.end())) for m in REDUCED_MOTION.finditer(body)
    ]
    live_rules = [r for r in rules if not any(a <= r[2] < b for a, b in motion)]

    def at(idx):
        return line_of(body, idx)

    def line_text(idx):
        start = body.rfind("\n", 0, idx) + 1
        end = body.find("\n", idx)
        return body[start : len(body) if end < 0 else end]

    def direct_text(offset, name):
        parsed = read_tag(body, offset + 1 + len(name))
        found = re.match(r"([^<]*)<", body[parsed[0] :]) if parsed else None
        return parsed, (re.sub(r"\s+", " ", found.group(1)).strip() if found else "")

    # S19 / S20 - an accent border on one side of a card, or on a rounded one.
    # S19 reports only a box rounded 4px or more on both corners away from the stripe (impeccable side-tab).
    accents = SideAccents(path, body, rules, tags, rep, at)
    accents.check_tags(tags)
    accents.check_declarations(line_text)
    check_rounded_accent_css(body, rep, rel, at)

    # S21 - bounce and elastic easing.
    keyframes = parse_keyframes(body)
    check_bounce(body, keyframes, rep, rel, at)

    # S29 marquee, S18 pulsing dot and S22 blinking cursor: infinite animations read through their keyframes.
    pulse_merged = check_infinite_animations(keyframes, body, rep, rel, at, live_rules)

    check_pulsing_dots(body, pulse_merged, rep, rel, at, tags)
    blink_classes = {
        s.lstrip(".")
        for s, decls, *_ in live_rules
        if re.fullmatch(r"\.[\w-]+", s)
        for n in infinite_animation_names(decls)
        if n in keyframes and toggles_visibility(keyframes[n])
    }
    check_blinking_glyphs(tags, blink_classes, direct_text, rep, rel, at)

    check_clip_paths(body, rep, rel, at)

    check_washed_rasters(body, rep, rel, at)

    check_shadows(body, rep, rel, at)

    check_radial_glows(body, rep, rel, at)

    check_images_and_backgrounds(body, path, rep, rel, at)

    check_theme_scales(rel, body, rep, totals["scales"])
    check_tracking(rel, path, body, tags, rep, direct_text)


def check_clip_paths(body, rep, rel, at):
    """S23 on one file."""
    # S23 - an organic clip-path.
    for m in CLIP_PATH.finditer(body):
        kind = m.group(1).lower()
        end = balanced_end(body, m.end() - 1)
        args = (
            body[m.end() : end - 1]
            if end > 0
            else re.split(r"[;}]", body[m.end() :], maxsplit=1)[0]
        )
        if kind == "path":
            curves = len(CLIP_CURVE.findall(args))
            if curves >= 3:
                rep.add(
                    "WARN",
                    "S23",
                    rel,
                    at(m.start()),
                    f"clip-path: path() with {curves} curve segments approximates a blob or torn edge",
                )
            continue
        points = split_top(args)
        off_grid = sum(
            1
            for p in points
            for n in SIGNED_NUM.findall(p)
            if safe_float(n) is not None
            and abs(safe_float(n) - round(safe_float(n) / 25) * 25) > 0.5
        )
        if (
            len(points) >= 10
            and off_grid >= len(points)
            and not polygon_is_rectilinear(points)
            and not polygon_is_zigzag(points)
        ):
            rep.add(
                "WARN",
                "S23",
                rel,
                at(m.start()),
                f"clip-path: polygon() with {len(points)} vertices approximates an organic contour",
            )


def run(targets, theme_path):
    if isinstance(targets, str):
        targets = [targets]
    rep = Report()
    totals = {
        "off_token_colors": set(),
        "families": set(),
        "radii": {},
        "shadow_alphas": {},
    }
    known = theme_colors(theme_path)
    totals["theme_names"] = theme_color_names(theme_path)
    totals["scales"] = theme_scales(theme_path)

    files = collect_files(targets)
    for path in files:
        with open(path, encoding="utf-8", errors="replace") as handle:
            text = handle.read()
        check_file(path, text, known, rep, totals)

    check_totals(rep, totals)
    return rep, files, known


def main():
    parser = argparse.ArgumentParser(description="Run product-ui slop checks S1-S37.")
    parser.add_argument("path", nargs="+", help="files or directories to check")
    parser.add_argument(
        "--theme", help="path to theme.css (found automatically when omitted)"
    )
    parser.add_argument(
        "--json", action="store_true", help="emit machine-readable output"
    )
    args = parser.parse_args()

    missing = [p for p in args.path if not os.path.exists(p)]
    if missing:
        print(f"FAIL: no such path: {', '.join(missing)}", file=sys.stderr)
        return 1

    theme_path = args.theme or find_theme(args.path)
    rep, files, known = run(args.path, theme_path)
    status = "FAIL" if rep.errors else "PASS"

    if args.json:
        print(
            json.dumps(
                {
                    "status": status,
                    "theme": theme_path,
                    "theme_colors": len(known),
                    "files_checked": len(files),
                    "error_count": len(rep.errors),
                    "warning_count": len(rep.warnings),
                    "findings": rep.findings,
                },
                indent=2,
            )
        )
    else:
        if not theme_path:
            print("note: no theme.css found; every colour literal counts as off-token")
        for item in rep.findings:
            print(
                f"{item['severity']:<5} [{item['id']}] {item['file']}:{item['line']}: {item['message']}"
            )
        print(
            f"{status}: {len(rep.errors)} error(s), {len(rep.warnings)} warning(s) "
            f"across {len(files)} file(s)"
        )

    return 1 if rep.errors else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(
        encoding="utf-8"
    )  # a cp932 or cp1252 console cannot print Japanese
    sys.stderr.reconfigure(encoding="utf-8")
    sys.exit(main())
