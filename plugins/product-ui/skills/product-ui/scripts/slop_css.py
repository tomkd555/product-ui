"""Reading CSS: colours, declarations, rules and keyframes."""

import bisect
import math
import re

from slop_files import innermost_blocks, safe_float
from slop_style_checks import NAMED_COLORS, NEUTRAL_KEYWORDS, _num


def to_rgba(text):
    """(r, g, b, a) with channels 0..255 and alpha 0..1 for a hex, rgb(), hsl(), oklch() or named colour; else None."""
    text = text.strip().lower()
    if text in NAMED_COLORS:
        return NAMED_COLORS[text]
    try:
        if text.startswith("#"):
            digits = text[1:]
            if len(digits) in (3, 4):
                digits = "".join(ch * 2 for ch in digits)
            if len(digits) not in (6, 8):
                return None
            alpha = int(digits[6:], 16) / 255 if len(digits) == 8 else 1.0
            return (
                int(digits[0:2], 16),
                int(digits[2:4], 16),
                int(digits[4:6], 16),
                alpha,
            )
        match = re.match(r"(rgba?|hsla?|oklch)\((.*)\)$", text, re.DOTALL)
        if not match:
            return None
        parts = [p for p in re.split(r"[\s,/]+", match.group(2).strip()) if p]
        if len(parts) < 3:
            return None
        alpha = _num(parts[3]) if len(parts) > 3 else 1.0
        kind = match.group(1)
        if kind.startswith("rgb"):
            return tuple(
                255 * _num(p) if p.endswith("%") else float(p) for p in parts[:3]
            ) + (alpha,)
        if kind.startswith("hsl"):
            hue, sat, light = (
                float(parts[0].replace("deg", "")),
                _num(parts[1]),
                _num(parts[2]),
            )
            chroma = (1 - abs(2 * light - 1)) * sat
            x = chroma * (1 - abs((hue / 60) % 2 - 1))
            m = light - chroma / 2
            r, g, b = [
                (chroma, x, 0),
                (x, chroma, 0),
                (0, chroma, x),
                (0, x, chroma),
                (x, 0, chroma),
                (chroma, 0, x),
            ][int(hue % 360 // 60)]
            return ((r + m) * 255, (g + m) * 255, (b + m) * 255, alpha)
        lightness, chroma, hue = (
            _num(parts[0]),
            float(parts[1]),
            math.radians(float(parts[2].replace("deg", ""))),
        )
        a, b = chroma * math.cos(hue), chroma * math.sin(hue)
        l_ = (lightness + 0.3963377774 * a + 0.2158037573 * b) ** 3
        m_ = (lightness - 0.1055613458 * a - 0.0638541728 * b) ** 3
        s_ = (lightness - 0.0894841775 * a - 1.2914855480 * b) ** 3
        linear = (
            4.0767416621 * l_ - 3.3077115913 * m_ + 0.2309699292 * s_,
            -1.2684380046 * l_ + 2.6097574011 * m_ - 0.3413193965 * s_,
            -0.0041960863 * l_ - 0.7034186147 * m_ + 1.7076147010 * s_,
        )
        gamma = [
            255
            * min(
                1,
                max(0, 12.92 * v if v <= 0.0031308 else 1.055 * v ** (1 / 2.4) - 0.055),
            )
            for v in linear
        ]
        return (*gamma, alpha)
    except (ValueError, IndexError, OverflowError):
        return None


def spread(rgba):
    return max(rgba[:3]) - min(rgba[:3])


def luminance(rgba):
    def lin(c):
        c /= 255
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4

    return 0.2126 * lin(rgba[0]) + 0.7152 * lin(rgba[1]) + 0.0722 * lin(rgba[2])


def is_neutral_colour(color):
    """impeccable isNeutralAuthoredColor: a keyword, or a colour whose channels spread under 30."""
    color = re.sub(r"\s*!important\s*$", "", color.strip().lower())
    if color in NEUTRAL_KEYWORDS:
        return True
    rgba = to_rgba(color)
    return rgba is not None and spread(rgba) < 30


def split_top(text, sep=","):
    """Split on sep outside parentheses."""
    parts, depth, start = [], 0, 0
    for i, ch in enumerate(text):
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        elif ch == sep and depth == 0:
            parts.append(text[start:i])
            start = i + 1
    parts.append(text[start:])
    return [p.strip() for p in parts if p.strip()]


def decl_scope(body, idx):
    """The declaration block, or the tag, that holds the offset idx."""
    open_b, close_b, lt = (
        body.rfind("{", 0, idx),
        body.find("}", idx),
        body.rfind("<", 0, idx),
    )
    if lt > open_b:
        end = body.find(">", idx)
        return body[lt : len(body) if end < 0 else end]
    return body[open_b + 1 : len(body) if close_b < 0 else close_b]


def parse_decls(block):
    decls = {}
    for part in block.split(";"):
        if ":" in part:
            prop, value = part.split(":", 1)
            decls[prop.strip().lower()] = value.strip()
    return decls


def px_length(text):
    match = re.fullmatch(r"(-?[\d.]+)(px|rem|em)?", text.strip().lower())
    number = safe_float(match.group(1)) if match else None
    if number is None or (match.group(2) is None and number != 0):
        return None
    return number * (16 if match.group(2) in ("rem", "em") else 1)


def block_end(body, start):
    """Index just after the brace block whose opening brace sits just before start."""
    depth, i = 1, start
    while i < len(body) and depth:
        depth += (body[i] == "{") - (body[i] == "}")
        i += 1
    return i


def parse_keyframes(body):
    """name -> keyframes body for every @keyframes in the text."""
    return {
        m.group(1): body[m.end() : block_end(body, m.end()) - 1]
        for m in re.finditer(r"@(?:-webkit-)?keyframes\s+([\w-]+)\s*\{", body)
    }


def rule_blocks(body):
    """(selector, decls, selector offset, open brace, close brace) of each innermost rule that is not a keyframe step.

    One pass over the braces, so the cost is linear in the text.
    """
    ranges = [
        (m.start(), block_end(body, m.end()))
        for m in re.finditer(r"@(?:-webkit-)?keyframes\s+[\w-]+\s*\{", body)
    ]
    starts = [a for a, _ in ranges]
    for before, start, end in innermost_blocks(body):
        i = bisect.bisect_right(starts, start) - 1
        if i >= 0 and start < ranges[i][1]:
            continue
        group = body[before + 1 : start]
        selector = group.strip().split("\n")[-1].strip()
        if selector and not selector.startswith("@"):
            yield (
                selector,
                parse_decls(body[start + 1 : end]),
                before + 1 + len(group.rstrip()) - len(selector),
                start,
                end,
            )


SCALE_FN = re.compile(r"scale(?:[xyz]|3d)?\(([^()]*)\)", re.IGNORECASE)


BEZIER = re.compile(
    r"cubic-bezier\(\s*([-\d.]+)\s*,\s*([-\d.]+)\s*,\s*([-\d.]+)\s*,\s*([-\d.]+)\s*\)",
    re.IGNORECASE,
)


def factors_within_unit(text):
    tokens = [t for t in re.split(r"[\s,]+", text.strip()) if t]
    return bool(tokens) and all(
        re.fullmatch(r"\d*\.?\d+", t) and float(t) <= 1 for t in tokens
    )


def transform_only_shrinks(value):
    rest, found = value, False
    while rest:
        match = SCALE_FN.match(rest)
        if not match or not factors_within_unit(match.group(1)):
            return False
        found, rest = True, rest[match.end() :].lstrip()
    return found


def opacity_within_pulse(value):
    return True


def scale_within_pulse(value):
    return value == "none" or factors_within_unit(value)


def transform_within_pulse(value):
    return value == "none" or transform_only_shrinks(value)


def timing_within_pulse(value):
    curves = [[safe_float(g) for g in b] for b in BEZIER.findall(value)]
    return (
        "var(" not in value
        and "linear(" not in value
        and all(None not in b and 0 <= b[1] <= 1 and 0 <= b[3] <= 1 for b in curves)
    )


PULSE_DECL_CHECKS = {
    "opacity": opacity_within_pulse,
    "scale": scale_within_pulse,
    "transform": transform_within_pulse,
    "animation-timing-function": timing_within_pulse,
}


def keyframes_only_pulse(kf_body):
    """impeccable keyframes_only_pulse: every declaration scales within 0..1, fades, or eases inside its range."""
    any_decl = False
    for step in re.finditer(r"\{([^{}]*)\}", kf_body):
        for prop, value in parse_decls(step.group(1)).items():
            value = (
                re.sub(r"\s*!important$", "", value, flags=re.IGNORECASE)
                .strip()
                .lower()
            )
            any_decl = True
            check = PULSE_DECL_CHECKS.get(prop)
            if not (check and check(value)):
                return False
    return any_decl


OPACITY_DECL = re.compile(r"\bopacity\s*:", re.IGNORECASE)


BOX_SHADOW_DECL = re.compile(r"\bbox-shadow\s*:", re.IGNORECASE)


TRANSFORM_SCALE = re.compile(r"\btransform\s*:[^;{}]*\bscale", re.IGNORECASE)


KEYFRAME_STEP = re.compile(r"([^{};]+)\{([^{}]*)\}")


SCALE_NAME = re.compile(r"\b(scale(?:x|y|z|3d)?)\(", re.IGNORECASE)


TRANSLATE_FN = re.compile(r"translate(?:x|y|z|3d)?\([^)]*\)", re.IGNORECASE)


ZERO_OFFSET = re.compile(r"-?0(?:px|%|rem|em)?")


PULSE_TRAVEL_MIN_PX = 4.0


PULSE_OFFSET_PROPS = (
    "left",
    "right",
    "top",
    "bottom",
    "inset-inline-start",
    "inset-inline-end",
    "inset-block-start",
    "inset-block-end",
    "margin-left",
    "margin-right",
    "margin-top",
    "margin-bottom",
    "margin-inline-start",
    "margin-inline-end",
    "margin-block-start",
    "margin-block-end",
)


OPPOSITE = dict(
    zip(
        PULSE_OFFSET_PROPS,
        (
            "right",
            "left",
            "bottom",
            "top",
            "inset-inline-end",
            "inset-inline-start",
            "inset-block-end",
            "inset-block-start",
            "margin-right",
            "margin-left",
            "margin-bottom",
            "margin-top",
            "margin-inline-end",
            "margin-inline-start",
            "margin-block-end",
            "margin-block-start",
        ),
    )
)


def decl_map(block):
    """parse_decls with a trailing !important removed from each value."""
    return {
        prop: re.sub(r"\s*!important\s*$", "", value, flags=re.IGNORECASE).strip()
        for prop, value in parse_decls(block).items()
    }


def length_px(value):
    match = re.fullmatch(r"(-?[0-9.]+)(px|rem|em)", value.strip(), re.IGNORECASE)
    number = safe_float(match.group(1)) if match else None
    if number is None:
        return None
    return number if match.group(2).lower() == "px" else number * 16


def translate_component(value):
    """(px, percent) of one translation component, or None when it cannot be read."""
    value = value.strip()
    if ZERO_OFFSET.fullmatch(value):
        return (0.0, 0.0)
    if value.endswith("%"):
        number = value[:-1].strip()
        parsed = safe_float(number) if re.fullmatch(r"[0-9.+-]+", number) else None
        return None if parsed is None else (0.0, parsed)
    px = length_px(value)
    return None if px is None else (px, 0.0)


def add_axis(axes, i, part):
    axes[i] = (
        (axes[i][0] + part[0], axes[i][1] + part[1])
        if axes[i] is not None and part is not None
        else None
    )


def step_translation(decls):
    """Per axis (x, y, z) the (px, percent) a step translates by, None for an axis it cannot read; None without a transform or translate."""
    transform, translate = decls.get("transform"), decls.get("translate")
    if transform is None and translate is None:
        return None
    transform = transform.strip().lower() if transform is not None else None
    out = [(0.0, 0.0)] * 3
    if transform is not None:
        if "matrix" in transform:
            return [None] * 3
        first = TRANSLATE_FN.search(transform)
        if first and any(
            word in transform[: first.start()]
            for word in ("scale", "rotate", "skew", "perspective")
        ):
            return [None] * 3
        for m in TRANSLATE_FN.finditer(transform):
            call = m.group(0)
            name, inner = call[: call.index("(")], call[call.index("(") + 1 : -1]
            if "(" in inner:
                for i in {"translatex": [0], "translatey": [1], "translatez": [2]}.get(
                    name, [0, 1, 2]
                ):
                    out[i] = None
                continue
            args = [a.strip() for a in inner.split(",")]
            if name in ("translatex", "translatey", "translatez"):
                add_axis(out, "xyz".index(name[-1]), translate_component(args[0]))
            else:
                for i in range(3):
                    add_axis(
                        out,
                        i,
                        (0.0, 0.0) if i >= len(args) else translate_component(args[i]),
                    )
    if translate is not None and translate.strip().lower() != "none":
        for i, token in enumerate(translate.lower().split()[:3]):
            add_axis(out, i, translate_component(token))
    return out
