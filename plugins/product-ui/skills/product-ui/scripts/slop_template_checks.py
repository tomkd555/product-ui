"""The checks of radial glows, pulsing dots, template chrome, template tells and tracking."""

import re

from slop_corners import STYLE_ATTR, collect_pulse_keyframes
from slop_css import decl_map, px_length, split_top, spread, to_rgba
from slop_files import (
    balanced_end,
    blank,
    has_token,
    innermost_blocks,
    line_of,
    safe_float,
    skip_link,
)
from slop_generated_checks import TW_TEXT_PX, TW_TEXT_SIZE, scope_decls
from slop_generated_patterns import (
    BG_DECL,
    CRUSHED_EM,
    CRUSHED_EM_DISPLAY,
    DISPLAY_PX,
    LETTER_SPACING_ANY,
    PULSE_NAME,
    RADIAL,
    RADIAL_GLOW_MIN_EFFECTIVE_ALPHA,
    TRACKING_EM,
    TW_DOT_SIZE,
    TW_FONT_SIZE,
    TW_PULSE,
    TW_TRACKING,
    WIDE_EM,
    dark_page,
    infinite_animation_names,
    is_cjk_text,
    is_round_dot,
)
from slop_markup import (
    check_entrances,
    check_gradient_text_and_glass,
    check_states,
    class_tokens,
    next_sibling_tag,
    open_tags,
    read_tag,
    tracking_em,
)
from slop_patterns import (
    ARROW_LINK,
    CLASS_SELECTOR,
    DOT_JOINED,
    EYEBROW_EM,
    EYEBROW_NEXT,
    HEAD_BLOCK,
    PULSE_CLASS,
    PULSE_TEXT,
    TAG_OPEN,
    TOAST_HANDLER,
    UPPERCASE_DECL,
)
from slop_style_checks import COLOR_TOKEN


def eyebrow_offsets(body, tags):
    """Offsets of the elements that are uppercase, track 0.05em or more and sit before an h1, h2 or h3.

    Uppercase and tracking come from the element's classes, its style attribute and the rules of
    the file whose class selectors it carries.
    """
    rules = {}  # class -> [uppercase, tracking em]
    for before, start, end in innermost_blocks(body):
        declarations = body[start + 1 : end]
        if (
            "letter-spacing" not in declarations
            and "text-transform" not in declarations
        ):
            continue
        upper, em = (
            bool(UPPERCASE_DECL.search(declarations)),
            tracking_em(declarations, None),
        )
        if upper or em:
            for cls in CLASS_SELECTOR.findall(body[before + 1 : start]):
                entry = rules.setdefault(cls, [False, 0])
                entry[0], entry[1] = entry[0] or upper, max(entry[1], em)
    found = []
    for offset, name, attrs in tags:
        if name == "@apply":
            continue
        upper = has_token(attrs, "uppercase") or bool(UPPERCASE_DECL.search(attrs))
        em = tracking_em(attrs, tag_font_px(attrs))
        for cls in class_tokens(attrs):
            if cls in rules:
                upper, em = upper or rules[cls][0], max(em, rules[cls][1])
        if (
            upper
            and em >= EYEBROW_EM
            and next_sibling_tag(body, offset, name) in EYEBROW_NEXT
        ):
            found.append(offset)
    return found


def check_template_tells(path, body, rep):
    """S12-S16 and S18 (warnings) and S17 (error): default-looking effects and controls that do nothing."""
    rel = path
    tags = list(open_tags(body))

    check_gradient_text_and_glass(tags, rep, rel, body)

    check_entrances(tags, rep, rel, body)

    check_template_chrome(body, tags, rep, rel)

    check_states(path, body, rep, rel)

    # S18 - a pulsing badge whose whole text is New, Live or 新着.
    for offset, name, attrs in tags:
        if name == "@apply" or not PULSE_CLASS.search(attrs):
            continue
        parsed = read_tag(body, offset + 1 + len(name))
        if parsed and not parsed[2] and PULSE_TEXT.match(body, parsed[0]):
            rep.add(
                "WARN",
                "S18",
                rel,
                line_of(body, offset),
                "a pulsing New or Live badge; name the state or the action, or drop the badge",
            )

    # S17 - a handler whose whole body is a toast or alert.
    for match in TOAST_HANDLER.finditer(body):
        end = balanced_end(body, match.end() - 1)
        tail = r"\s*;?\s*\}\s*\}" if match.group(1) else r"\s*\}"
        if end > 0 and re.match(tail, body[end:]):
            rep.add(
                "ERROR",
                "S17",
                rel,
                line_of(body, match.start()),
                "the handler only shows a toast or alert, so the control reports an effect it does not have; "
                "do the work, or show the control disabled or leave it out",
            )


def check_template_chrome(body, tags, rep, rel):
    """S15 on one file."""
    # S15 - template chrome.
    chrome = eyebrow_offsets(body, tags)
    if len(chrome) >= 2:
        rep.add(
            "WARN",
            "S15",
            rel,
            line_of(body, min(chrome)),
            f"{len(chrome)} spaced uppercase labels above a heading; the small uppercase eyebrow is template chrome",
        )
    for match in ARROW_LINK.finditer(body):
        if skip_link(match.group(1), match.group(2)):
            continue
        rep.add(
            "WARN",
            "S15",
            rel,
            line_of(body, match.start(3)),
            f"link or button text ends in {match.group(3)}; the label alone names the action",
        )
    visible = HEAD_BLOCK.sub(lambda m: blank(m.group(0)), body)
    for tag, parsed in [
        (t, read_tag(visible, t.end()))
        for t in TAG_OPEN.finditer(visible)
        if not t.group(1)
    ]:
        if parsed:
            visible = (
                visible[: tag.end()]
                + blank(visible[tag.end() : parsed[0] - 1])
                + visible[parsed[0] - 1 :]
            )
    for match in DOT_JOINED.finditer(visible):
        rep.add(
            "WARN",
            "S15",
            rel,
            line_of(body, match.start() + 1),
            "text joins three or more parts with a middle dot; use a list or separate elements",
        )


def check_pulsing_dots(body, pulse_merged, rep, rel, at, tags):
    """S18 on one file."""
    # S18 - a small round element with an infinite pulse (impeccable pulsing-dot): one finding per selector.
    pulses = collect_pulse_keyframes(body)
    for selector, (offset, decls) in pulse_merged.items():
        pulse_name = next(
            (
                n
                for n in infinite_animation_names(decls)
                if (pulses[n] if n in pulses else PULSE_NAME.search(n))
            ),
            None,
        )
        width = px_length(decls.get("width", decls.get("inline-size", "")))
        height = px_length(decls.get("height", decls.get("block-size", "")))
        if (
            pulse_name
            and width is not None
            and height is not None
            and 2 <= width <= 16
            and 2 <= height <= 16
            and max(width, height) <= 1.5 * min(width, height)
            and is_round_dot(decls.get("border-radius", ""), width, height)
        ):
            rep.add(
                "WARN",
                "S18",
                rel,
                at(offset),
                f"{selector}: {width:g}x{height:g}px dot with an infinite {pulse_name!r} animation simulates liveness; "
                "keep a static indicator with a label",
            )
    seen_classes = set()
    for offset, name, attrs in tags:
        if name == "@apply" or not TW_PULSE.search(attrs):
            continue
        classes = " ".join(class_tokens(attrs))
        if (
            not has_token(classes, "rounded-full")
            or not TW_DOT_SIZE.search(classes)
            or classes in seen_classes
        ):
            continue
        w, h = tw_side_px(classes, "w"), tw_side_px(classes, "h")
        if (
            w is not None
            and h is not None
            and (not (2 <= w <= 16 and 2 <= h <= 16) or max(w, h) > 1.5 * min(w, h))
        ):
            continue
        seen_classes.add(classes)
        rep.add(
            "WARN",
            "S18",
            rel,
            at(offset),
            "a small rounded element with animate-ping or animate-pulse simulates liveness; "
            "keep a static indicator with a label",
        )


def check_radial_glows(body, rep, rel, at):
    """S27 and S28 on one file."""
    # S27 radial halo on a dark page, S28 faint accent spotlight.
    halo_dark = None
    for m in BG_DECL.finditer(body):
        value = m.group(1)
        if re.search(r"url\s*\(", value, re.IGNORECASE):
            continue
        for g in RADIAL.finditer(value):
            if g.group(1):
                continue
            end = balanced_end(value, g.end() - 1)
            args = split_top(value[g.end() : (end if end > 0 else len(value) + 1) - 1])
            stops = [a for a in args if COLOR_TOKEN.search(a)]
            if len(args) < 2 or len(stops) < 2:
                continue
            colors = [to_rgba(COLOR_TOKEN.search(s).group(0)) for s in stops]
            first, last = colors[0], colors[-1]
            if first is None or last is None or last[3] > 0.05:
                continue
            px_stop = any(
                abs(f) <= 24
                for s in stops
                for f in (safe_float(p) for p in re.findall(r"(-?[0-9.]+)px\b", s))
                if f is not None
            )
            if not px_stop and first[3] >= 0.7 and spread(first) >= 24:
                if halo_dark is None:
                    halo_dark = dark_page(body)
                if halo_dark:
                    if rep.add(
                        "WARN",
                        "S27",
                        rel,
                        at(m.start()),
                        f"radial-gradient halo ({stops[0].split()[0]} to transparent) on a dark page; "
                        "the same tell as a glowing shadow",
                    ):
                        break
            tinted = [c for c in colors if c is not None and c[3] > 0.05]
            decls = scope_decls(body, m.start())
            w, h = px_length(decls.get("width", "")), px_length(decls.get("height", ""))
            opacity = safe_float(decls.get("opacity", "1"))
            opacity = 1.0 if opacity is None else min(1.0, max(0.0, opacity))
            if (
                tinted
                and len(tinted) <= 2
                and all(c[3] < 0.45 for c in tinted)
                and any(spread(c) >= 24 for c in tinted)
                and any(
                    spread(c) >= 24
                    and c[3] * opacity >= RADIAL_GLOW_MIN_EFFECTIVE_ALPHA
                    for c in tinted
                )
                and not (w is not None and h is not None and (w < 240 or h < 160))
            ):
                if rep.add(
                    "WARN",
                    "S28",
                    rel,
                    at(m.start()),
                    "accent-coloured radial-gradient fading to transparent behind a section reads as a "
                    "spotlight cloud; use a plain surface",
                ):
                    break


def tw_side_px(classes, side):
    """The px size the first unprefixed Tailwind spacing class (w-2, h-1.5) of side gives, at the 4px step; else None."""
    for token in classes.split():
        number = (
            safe_float(token[len(side) + 1 :])
            if token.startswith(side + "-")
            and re.fullmatch(r"[\d.]+", token[len(side) + 1 :])
            else None
        )
        if number is not None:
            return number * 4
    return None


def font_size_px(value):
    """A font size in px; a clamp() is judged by its larger readable endpoint."""
    value = re.sub(r"\s*!important\s*$", "", value.strip().lower())
    clamp = re.fullmatch(r"clamp\((.*)\)", value)
    if clamp:
        args = split_top(clamp.group(1))
        ends = [px_length(a) for a in (args[0], args[2])] if len(args) == 3 else []
        return max([e for e in ends if e], default=None)
    return px_length(value)


def tag_font_px(attrs):
    """The largest font size a tag sets through Tailwind classes or its style attribute, in px."""
    sizes = [TW_TEXT_PX[m.group(1)] for m in TW_TEXT_SIZE.finditer(attrs)]
    sizes += [px_length(m.group(1)) for m in TW_FONT_SIZE.finditer(attrs)]
    style = STYLE_ATTR.search(attrs)
    if style:
        sizes.append(
            font_size_px(
                decl_map(style.group(1) or style.group(2) or "").get("font-size", "")
            )
        )
    return max([x for x in sizes if x], default=None)


def check_tracking(rel, path, body, tags, rep, direct_text):
    """S36 crushed and S37 wide letter-spacing (impeccable extreme-negative-tracking and wide-tracking).

    The Japanese exemption reads the text of a markup file. A stylesheet carries no element text, so it takes none.
    """
    visible = re.sub(
        r"<[^>]*>",
        " ",
        re.sub(
            r"<(script|style)\b.*?</\1\s*>", " ", body, flags=re.DOTALL | re.IGNORECASE
        ),
    )
    cjk_file = not path.endswith(".css") and is_cjk_text(visible)
    for m in LETTER_SPACING_ANY.finditer(body):
        value, unit = safe_float(m.group(1)), (m.group(2) or "").lower()
        if value is None:
            continue
        scope = scope_decls(body, m.start())
        size = font_size_px(scope.get("font-size", ""))
        if unit == "em":
            em = value
        elif size:
            em = value * (16 if unit == "rem" else 1) / size
        else:
            continue
        if cjk_file:
            continue
        if em < (CRUSHED_EM_DISPLAY if size and size >= DISPLAY_PX else CRUSHED_EM):
            rep.add(
                "WARN",
                "S36",
                rel,
                line_of(body, m.start()),
                f"letter-spacing {em:.2f}em is tighter than the letters keep their shapes; tighten display type optically",
            )
        elif em > WIDE_EM and scope.get("text-transform", "").lower() != "uppercase":
            rep.add(
                "WARN",
                "S37",
                rel,
                line_of(body, m.start()),
                f"letter-spacing {em:.2f}em on body text; reserve wide tracking for short uppercase labels",
            )
    for offset, name, attrs in tags:
        if name == "@apply":
            continue
        for m in TW_TRACKING.finditer(attrs):
            em = safe_float(m.group(2)) if m.group(2) else TRACKING_EM[m.group(1)]
            _, text = direct_text(offset, name)
            if em is None or len(text) <= 20 or is_cjk_text(text):
                continue
            size = tag_font_px(attrs)
            if em < (CRUSHED_EM_DISPLAY if size and size >= DISPLAY_PX else CRUSHED_EM):
                rep.add(
                    "WARN",
                    "S36",
                    rel,
                    line_of(body, offset),
                    f"{m.group(0)} is tighter than the letters keep their shapes",
                )
            elif (
                em > WIDE_EM
                and not has_token(attrs, "uppercase")
                and not (text.upper() == text and len(text) <= 40)
            ):
                rep.add(
                    "WARN",
                    "S37",
                    rel,
                    line_of(body, offset),
                    f"{m.group(0)} on body text; reserve wide tracking for short uppercase labels",
                )
