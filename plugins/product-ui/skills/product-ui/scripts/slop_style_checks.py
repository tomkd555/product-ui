"""The checks of colours, fonts, gradients, radii, shadows, emoji and dashes."""

import re

from colour import hex_to_oklch
from slop_files import balanced_end, blank, line_of, normalize_color, unused_style_spans
from slop_markup import in_element_text, is_fragment_reference, read_tag
from slop_patterns import (
    ACHROMATIC_SHADOW,
    ATTRIBUTE_SELECTOR,
    BLUE_HUES,
    BLUE_WORDS,
    EM_DASH,
    EMOJI,
    FONT_ARBITRARY,
    FONT_FACE_BLOCK,
    FONT_FAMILY,
    FORBIDDEN_FAMILIES,
    FUNC_COLOR,
    GENERIC_FAMILIES,
    GRADIENT_CALL,
    HEX,
    ICON_FACE_HINTS,
    MIN_CHROMA,
    MODERN_COLOR,
    MONOSPACE_HINTS,
    NEUTRAL_RADII,
    OKLCH_CALL,
    PALETTE_CLASS,
    PINK_WORDS,
    PURPLE_HUES,
    PURPLE_WORDS,
    RADIUS_DECL,
    SCRIPT_FACE,
    SHADOW_COLOR,
    SHADOW_DECL,
    STRING_LITERAL,
    STYLE_BLOCK,
    TAG_OPEN,
    TOKEN_COLOR,
    TW_FROM_PURPLE,
    TW_GRADIENT_STOP,
    TW_ROUNDED,
    TW_TO_PURPLE,
)


def check_colours(body, totals, rep, rel, path, known_colors):
    """S1 and S5 on one file."""
    # S1 - Tailwind default palette classes the theme does not define.
    for match in PALETTE_CLASS.finditer(body):
        name = f"{match.group(1)}-{match.group(2)}"
        if name not in totals["theme_names"]:
            rep.add(
                "ERROR",
                "S1",
                rel,
                line_of(body, match.start()),
                f"{match.group(0)} is a Tailwind default palette class; use a token utility "
                f"or define --color-{name} in the theme",
            )

    # S1 / S5 - colour literals outside the token set.
    selector_spans = [m.span() for m in ATTRIBUTE_SELECTOR.finditer(body)]
    style_spans = [m.span() for m in STYLE_BLOCK.finditer(body)]
    for pattern in (HEX, FUNC_COLOR, MODERN_COLOR):
        for match in pattern.finditer(body):
            raw = match.group(0)
            if any(a <= match.start() < b for a, b in selector_spans):
                continue
            if pattern is HEX and is_fragment_reference(body, match.start()):
                continue
            if (
                pattern is HEX
                and not path.endswith(".css")
                and in_element_text(body, match.start(), style_spans)
            ):
                continue
            if pattern is MODERN_COLOR:
                raw = raw.replace(
                    "_", " "
                )  # Tailwind writes spaces inside [...] as underscores
                if TOKEN_COLOR.search(raw) or ACHROMATIC_SHADOW.fullmatch(raw):
                    continue
            norm = normalize_color(raw)
            if norm in known_colors:
                continue
            totals["off_token_colors"].add(norm)
            rep.add(
                "ERROR",
                "S1",
                rel,
                line_of(body, match.start()),
                f"{raw} is not declared in the theme; use a token variable",
            )


def check_fonts(body, rel, rep, totals):
    """S2 and S4 on one file."""
    # S2 / S4 - font families.
    faces_blanked = FONT_FACE_BLOCK.sub(
        lambda m: blank(m.group(0)), body
    )  # a declared face is no usage
    for match in FONT_FAMILY.finditer(faces_blanked):
        stack = [part.strip().strip("'\"") for part in match.group(1).split(",")]
        if not stack:
            continue
        leading = stack[0].strip().strip("'\"")
        record_family(leading, rel, line_of(body, match.start()), rep, totals)
    for match in FONT_ARBITRARY.finditer(body):
        leading = match.group(1).replace("_", " ").split(",")[0].strip().strip("'\"")
        if leading.isdigit():
            continue  # font-[600] sets the weight
        record_family(leading, rel, line_of(body, match.start()), rep, totals)


def check_gradients(body, path, rep, rel):
    """S3 on one file."""
    # S3 - blue-to-purple gradients.
    unused = unused_style_spans(body, path)
    for match in GRADIENT_CALL.finditer(body):
        end = balanced_end(body, match.end() - 1)
        if end > 0 and gradient_is_blue_purple(body[match.start() : end]):
            if any(a <= match.start() < b for a, b in unused):
                continue
            rep.add(
                "ERROR",
                "S3",
                rel,
                line_of(body, match.start()),
                "gradient runs from a purple family to a blue or pink family",
            )
    for start, attrs in gradient_class_groups(body):
        stops = {m.group(1).lower() for m in TW_GRADIENT_STOP.finditer(attrs)}
        if stops & PURPLE_WORDS and stops & (BLUE_WORDS | PINK_WORDS):
            rep.add(
                "ERROR",
                "S3",
                rel,
                line_of(body, start),
                "gradient utility classes mix a purple family with a blue or pink family",
            )
        elif TW_FROM_PURPLE.search(attrs) and TW_TO_PURPLE.search(attrs):
            rep.add(
                "ERROR",
                "S3",
                rel,
                line_of(body, start),
                "gradient utility classes run from a purple, violet or indigo stop",
            )


def check_radii_and_shadows(body, totals):
    """S6 and S7 on one file."""
    # S6 - radius values.
    for match in RADIUS_DECL.finditer(body):
        for value in match.group(1).split():
            norm = value.strip().lower()
            if norm not in NEUTRAL_RADII:
                totals["radii"].setdefault(norm, 0)
                totals["radii"][norm] += 1
    for match in TW_ROUNDED.finditer(body):
        norm = match.group(1).strip().lower()
        if norm not in NEUTRAL_RADII:
            totals["radii"].setdefault(norm, 0)
            totals["radii"][norm] += 1

    # S7 - shadow alpha.
    for match in SHADOW_DECL.finditer(body):
        for color in SHADOW_COLOR.finditer(match.group(1)):
            value = color_alpha(color.group(1))
            if value is not None:
                totals["shadow_alphas"][value] = (
                    totals["shadow_alphas"].get(value, 0) + 1
                )


def check_emoji_and_dashes(body, rep, rel):
    """S8 and S9 on one file."""
    # S8 - emoji standing in for icons.
    for match in re.finditer(
        r"<([A-Za-z][\w.:-]*)\b[^>]*>\s*(" + EMOJI.pattern + r")\s*</\1\s*>", body
    ):
        if not spans_aria_hidden(body, match):
            rep.add(
                "WARN",
                "S8",
                rel,
                line_of(body, match.start(2)),
                f"{match.group(2)} sits alone in an element; use an icon from a set",
            )
    for match in re.finditer(
        r"<(li|button|a|h[1-6])\b[^>]*>\s*(" + EMOJI.pattern + r")", body
    ):
        if not spans_aria_hidden(body, match):
            rep.add(
                "WARN",
                "S8",
                rel,
                line_of(body, match.start(2)),
                f"{match.group(2)} leads the content of a <{match.group(1)}>; use an icon from a set",
            )

    # S9 - em-dashes in visible text.
    visible = re.sub(
        r"<(code|pre|script|style)\b.*?</\1\s*>",
        " ",
        body,
        flags=re.DOTALL | re.IGNORECASE,
    )
    for tag in reversed(list(TAG_OPEN.finditer(visible))):
        if not tag.group(1):
            parsed = read_tag(visible, tag.end())
            if parsed:
                visible = visible[: tag.end()] + " " + visible[parsed[0] :]
    count = visible.count(EM_DASH)
    if count >= 3:
        rep.add("WARN", "S9", rel, 1, f"{count} em-dashes in visible text")


def spans_aria_hidden(text, match):
    """True when a line the match touches carries aria-hidden."""
    start = text.rfind("\n", 0, match.start()) + 1
    end = text.find("\n", match.end())
    return "aria-hidden" in text[start : len(text) if end < 0 else end]


def color_alpha(args):
    """Alpha written in the arguments of a colour function, or None when it has none."""
    if "/" in args:
        part = args.split("/", 1)[1]
    else:
        parts = args.split(",")
        if len(parts) < 4:
            return None
        part = parts[3]
    part = part.strip()
    try:
        return round(float(part[:-1]) / 100 if part.endswith("%") else float(part), 4)
    except ValueError:
        return None


def gradient_class_groups(body):
    """Yield (offset, class text) for each opening tag, each @apply line and each string outside a tag."""
    spans = []
    for tag in TAG_OPEN.finditer(body):
        parsed = None if tag.group(1) else read_tag(body, tag.end())
        if parsed:
            spans.append((tag.start(), parsed[0]))
            yield tag.start(), parsed[1]
    for literal in STRING_LITERAL.finditer(body):
        if TW_GRADIENT_STOP.search(literal.group(0)) and not any(
            a <= literal.start() < b for a, b in spans
        ):
            yield literal.start(), literal.group(0)
    for apply in re.finditer(r"@apply\b[^;}]*", body):
        yield apply.start(), apply.group(0)


def hex_hue(value):
    """OKLCH hue in degrees for a hex colour, or None when its chroma is below MIN_CHROMA."""
    digits = value.lstrip("#")
    if len(digits) in (3, 4):
        digits = "".join(ch * 2 for ch in digits[:3])
    if len(digits) < 6:
        return None
    try:
        _, chroma, hue = hex_to_oklch(digits[:6])
    except ValueError:
        return None
    return None if chroma < MIN_CHROMA else hue


def gradient_is_blue_purple(fragment):
    lowered = fragment.lower()
    purple_word = any(word in lowered for word in PURPLE_WORDS)
    if purple_word and any(word in lowered for word in BLUE_WORDS):
        return True
    if purple_word and re.search(r"\b(?:" + "|".join(PINK_WORDS) + r")\b", lowered):
        return True

    hues = []
    for match in OKLCH_CALL.finditer(fragment):
        parts = re.findall(r"[-+]?\d*\.?\d+", match.group(0))
        if len(parts) >= 3 and float(parts[1]) >= MIN_CHROMA:
            hues.append(float(parts[2]))
    for match in HEX.finditer(fragment):
        hue = hex_hue(match.group(0))
        if hue is not None:
            hues.append(hue)

    return any(PURPLE_HUES[0] <= h <= PURPLE_HUES[1] for h in hues) and any(
        BLUE_HUES[0] <= h < BLUE_HUES[1] or h > PURPLE_HUES[1] or h < 10 for h in hues
    )


def record_family(family, path, line, rep, totals):
    lowered = re.sub(r"\s*!important\s*$", "", family.strip().lower()).strip("'\" ")
    lowered = re.sub(r"\s+fallback$", "", lowered)
    if not lowered or lowered.startswith("var(") or lowered in GENERIC_FAMILIES:
        return
    if any(
        hint in lowered for hint in MONOSPACE_HINTS + ICON_FACE_HINTS
    ) or SCRIPT_FACE.search(lowered):
        return
    totals["families"].add(lowered)
    if lowered in FORBIDDEN_FAMILIES:
        rep.add(
            "WARN",
            "S2",
            path,
            line,
            f"{family!r} leads a font stack; it is what gets picked when no choice is made",
        )


def check_totals(rep, totals):
    if len(totals["off_token_colors"]) > 5:
        rep.add(
            "WARN",
            "S5",
            "(project)",
            1,
            f"{len(totals['off_token_colors'])} distinct colours outside the token set",
        )

    if len(totals["families"]) >= 3:
        listed = ", ".join(sorted(totals["families"]))
        rep.add(
            "ERROR",
            "S4",
            "(project)",
            1,
            f"{len(totals['families'])} font families in leading position: {listed}",
        )

    radii = totals["radii"]
    if len(radii) == 1:
        value, count = next(iter(radii.items()))
        if count >= 5:
            rep.add(
                "WARN",
                "S6",
                "(project)",
                1,
                f"radius {value} appears {count} times and is the only one in use",
            )

    alphas = totals["shadow_alphas"]
    if len(alphas) == 1:
        value, count = next(iter(alphas.items()))
        if 0.05 <= value <= 0.15 and count >= 3:
            rep.add(
                "WARN",
                "S7",
                "(project)",
                1,
                f"every shadow uses alpha {value} across {count} declarations",
            )


NAMED_COLORS = {
    "black": (0, 0, 0, 1),
    "white": (255, 255, 255, 1),
    "transparent": (0, 0, 0, 0),
    "gray": (128, 128, 128, 1),
    "grey": (128, 128, 128, 1),
    "silver": (192, 192, 192, 1),
    "red": (255, 0, 0, 1),
    "blue": (0, 0, 255, 1),
    "green": (0, 128, 0, 1),
    "lime": (0, 255, 0, 1),
    "yellow": (255, 255, 0, 1),
    "orange": (255, 165, 0, 1),
    "purple": (128, 0, 128, 1),
    "magenta": (255, 0, 255, 1),
    "fuchsia": (255, 0, 255, 1),
    "cyan": (0, 255, 255, 1),
    "aqua": (0, 255, 255, 1),
    "pink": (255, 192, 203, 1),
    "teal": (0, 128, 128, 1),
    "navy": (0, 0, 128, 1),
    "indigo": (75, 0, 130, 1),
    "violet": (238, 130, 238, 1),
}


COLOR_TOKEN = re.compile(
    r"\b(?:rgba?|hsla?|oklch)\((?:[^()]|\([^()]*\))*\)|#[0-9a-fA-F]{3,8}\b|(?<![\w-])(?:"
    + "|".join(NAMED_COLORS)
    + r")(?![\w-])",
    re.IGNORECASE,
)


NEUTRAL_KEYWORDS = {
    "transparent",
    "currentcolor",
    "black",
    "white",
    "gray",
    "grey",
    "silver",
    "dimgray",
    "dimgrey",
    "darkgray",
    "darkgrey",
    "lightgray",
    "lightgrey",
    "gainsboro",
    "whitesmoke",
}


def _num(token):
    token = token.strip()
    return float(token[:-1]) / 100 if token.endswith("%") else float(token)
