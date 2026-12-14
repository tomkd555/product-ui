"""Regular expressions and readers of the checks of generated screens."""

import re

from slop_corners import (
    BG_DECL_ANY,
    CUSTOM_PROP,
    DARK_BG,
    INLINE_BODY_STYLE,
    ROOT_BLOCK,
    TW_DARK_BG,
)
from slop_css import is_neutral_colour, luminance, px_length, split_top, to_rgba
from slop_files import safe_float
from slop_style_checks import COLOR_TOKEN


def is_neutral_border(text):
    """impeccable is_neutral_border_color: the colour after "solid" is neutral; a border with no colour word is not."""
    found = NEUTRAL_BORDER.search(text)
    return bool(found) and is_neutral_colour(found.group(1))


VAR_REF = re.compile(r"var\(\s*(--[\w-]+)\s*(?:,\s*([^()]*))?\)", re.IGNORECASE)


def resolve_vars(value, props, depth=0):
    """Replace var(--x[, fallback]) by what the file declares for --x, up to 8 levels deep."""

    def sub(match):
        found = props.get(match.group(1))
        if found is None:
            found = match.group(2)
        return (
            match.group(0)
            if found is None or depth >= 8
            else resolve_vars(found.strip(), props, depth + 1)
        )

    return VAR_REF.sub(sub, value)


def colour_of(text):
    token = COLOR_TOKEN.search(text)
    return to_rgba(token.group(0)) if token else None


def dark_page(body):
    """True when the file paints a near-black ground: a dark background on any selector, a dark Tailwind ground, or a root background."""
    for match in DARK_BG.finditer(body):
        rgba = colour_of(match.group(0).split(":", 1)[1])
        if rgba is None or luminance(rgba) < 0.1:
            return True
    if TW_DARK_BG.search(body):
        return True
    props = {m.group(1): m.group(2).strip() for m in CUSTOM_PROP.finditer(body)}
    scopes = [m.group(1) for m in ROOT_BLOCK.finditer(body)]
    inline = INLINE_BODY_STYLE.search(body)
    scopes += [inline.group(1)] if inline else []
    for scope in scopes:
        for decl in BG_DECL_ANY.finditer(scope):
            rgba = colour_of(resolve_vars(decl.group(1).strip(), props))
            if rgba and rgba[3] > 0.5 and luminance(rgba) < 0.1:
                return True
    return False


INFINITE = re.compile(r"(?<![\w-])infinite(?![\w-])", re.IGNORECASE)


ANIM_KEYWORDS = {
    "ease",
    "ease-in",
    "ease-out",
    "ease-in-out",
    "linear",
    "step-start",
    "step-end",
    "infinite",
    "normal",
    "reverse",
    "alternate",
    "alternate-reverse",
    "forwards",
    "backwards",
    "both",
    "none",
    "running",
    "paused",
    "initial",
    "inherit",
    "unset",
    "revert",
}


def infinite_animation_names(decls):
    names = []
    for layer in split_top(decls.get("animation", "")):
        if INFINITE.search(layer):
            for token in layer.split():
                if (
                    re.fullmatch(r"[A-Za-z_-][\w-]*", token)
                    and token.lower() not in ANIM_KEYWORDS
                ):
                    names.append(token)
                    break
    if INFINITE.search(decls.get("animation-iteration-count", "")):
        names += [
            n.strip()
            for n in decls.get("animation-name", "").split(",")
            if n.strip() and n.strip().lower() != "none"
        ]
    return names


ROUNDED_NONE = re.compile(r"(?<![\w-])rounded-none(?![\w-])")


ROUNDED_ANY = re.compile(r"(?<![\w-])rounded(?:-[\w.\[\]/%-]+)?(?![\w-])")


SAFE_ELEMENT = re.compile(
    r"<(?:blockquote|nav|pre|code|input|span|a)(?=[\s>])", re.IGNORECASE
)


SAFE_TAGS = {"blockquote", "nav", "pre", "code", "input", "span", "a"}


SIDE_TAB_TW = re.compile(r"(?<![\w-])border-[lrse]-(\d+)(?![\w-])")


SIDE_TAB_CSS = re.compile(
    r"border-(?:left|right)\s*:\s*(\d+)px\s+solid([^;}\n]*)", re.IGNORECASE
)


SIDE_TAB_WIDTH = re.compile(r"border-(?:left|right)-width\s*:\s*(\d+)px", re.IGNORECASE)


SIDE_TAB_INLINE = re.compile(
    r"border-inline-(?:start|end)\s*:\s*(\d+)px\s+solid", re.IGNORECASE
)


SIDE_TAB_INLINE_WIDTH = re.compile(
    r"border-inline-(?:start|end)-width\s*:\s*(\d+)px", re.IGNORECASE
)


NEUTRAL_BORDER = re.compile(
    r"solid\s+((?:rgba?|hsla?|oklch|oklab|lab|lch|hwb|color)\([^)]*\)|#[0-9a-fA-F]{3,8}\b|[a-zA-Z]+)",
    re.IGNORECASE,
)


RADIAL_GLOW_MIN_EFFECTIVE_ALPHA = 0.14


SIDE_TAB_JS = re.compile(
    r"border(?:Left|Right)\s*[:=]\s*[\"'`](\d+)px\s+solid", re.IGNORECASE
)


ACCENT_TW = re.compile(r"(?<![\w-])border-[tb]-(\d+)(?![\w-])")


ACCENT_CSS = re.compile(r"border-(?:top|bottom)\s*:\s*(\d+)px\s+solid", re.IGNORECASE)


TW_BOUNCE = re.compile(r"(?<![\w-])animate-bounce(?![\w-])")


BOUNCE_ANIM = re.compile(
    r"(?<![\w-])animation(?:-name)?\s*:\s*([^;{}]*(?:bounce|elastic|wobble|jiggle|spring)[^;{}]*)",
    re.IGNORECASE,
)


SHADOW_PROP = re.compile(
    r"""(?<![\w-])(box-shadow|text-shadow)\s*:\s*([^;{}\n"'<>]+)""", re.IGNORECASE
)


TW_SHADOW = re.compile(r"(?<![\w-])shadow-\[([^\]]+)\]")


RADIAL = re.compile(r"(?<![\w-])(repeating-)?radial-gradient\(", re.IGNORECASE)


BG_DECL = re.compile(r"(?<![\w-])background(?:-image)?\s*:\s*([^;{}]+)", re.IGNORECASE)


REPEATING = re.compile(r"repeating-(linear|radial|conic)-gradient\s*\(", re.IGNORECASE)


HAIRLINE = re.compile(r"\b\d{1,3}px\s*,\s*transparent\s+\d{1,3}px", re.IGNORECASE)


HAIRLINE_INVERTED = re.compile(
    r"transparent\s+calc\(100%\s*-\s*\d{1,3}px\)", re.IGNORECASE
)


GRID_BLOCK = re.compile(
    r"\{([^{}]*)\}|style\s*=\s*\"([^\"]*)\"|style\s*=\s*'([^']*)'", re.IGNORECASE
)


BG_SIZE_PX = re.compile(r"background-size\s*:[^;{}\"']*\b\d{1,3}px\b", re.IGNORECASE)


SHORTHAND_PX = re.compile(r"/\s*\d{1,3}px\b")


CLIP_PATH = re.compile(r"clip-path\s*:\s*(polygon|path)\s*\(", re.IGNORECASE)


CLIP_CURVE = re.compile(r"[CSQTAcsqta]")


SIGNED_NUM = re.compile(r"-?[0-9.]+")


MARQUEE_TAG = re.compile(r"<marquee\b", re.IGNORECASE)


TRANSLATE_X_PCT = re.compile(
    r"translate(?:[xX]|3[dD])?\(\s*(?:calc\(\s*)?(-?[0-9.]+)%", re.IGNORECASE
)


SCALE_OR_OPACITY = re.compile(r"scale\(|opacity\s*:", re.IGNORECASE)


IMG_TAG = re.compile(r"<img(?![\w-])", re.IGNORECASE)


ATTR = re.compile(
    r"""([^\s=/>{}]+)(?:\s*=\s*("[^"]*"|'[^']*'|\{(?:[^{}]|\{[^{}]*\})*\}|[^\s>]+))?"""
)


FONT_STACK = re.compile(r"font-family\s*:\s*([^;}\n]+)", re.IGNORECASE)


FONT_JS = re.compile(r"fontFamily\s*[:=]\s*[\"'`]([^\"'`]+)[\"'`]")


RADIUS_JS = re.compile(r"borderRadius\s*[:=]\s*[\"'`]([^\"'`]+)[\"'`]")


FONT_SIZE_DECL = re.compile(r"(?<![\w-])font-size\s*:\s*([^;}\n]+)", re.IGNORECASE)


FONT_SIZE_JS = re.compile(r"fontSize\s*[:=]\s*[\"'`]([^\"'`]+)[\"'`]")


TW_FONT_SIZE = re.compile(r"(?<![\w-])text-\[(-?[0-9.]+(?:px|rem))\]")


FONT_SIZE_LITERAL = re.compile(r"-?[0-9.]+(?:px|rem)")


GENERIC_FONTS = {
    "serif",
    "sans-serif",
    "monospace",
    "cursive",
    "fantasy",
    "system-ui",
    "ui-serif",
    "ui-sans-serif",
    "ui-monospace",
    "ui-rounded",
    "emoji",
    "math",
    "fangsong",
    "inherit",
    "initial",
    "unset",
}


LETTER_SPACING_ANY = re.compile(
    r"(?<![\w-])letter-spacing\s*:\s*(-?[\d.]+)(em|px|rem)?(?![\w-])", re.IGNORECASE
)


TW_TRACKING = re.compile(
    r"(?<![\w-])tracking-(tighter|tight|normal|wide|wider|widest|\[(-?[\d.]+)em\])(?![\w-])"
)


TRACKING_EM = {
    "tighter": -0.05,
    "tight": -0.025,
    "normal": 0.0,
    "wide": 0.025,
    "wider": 0.05,
    "widest": 0.1,
}


CRUSHED_EM, CRUSHED_EM_DISPLAY, DISPLAY_PX, WIDE_EM = -0.07, -0.09, 40.0, 0.05


CJK = re.compile("[ᄀ-ᇿ぀-ヿ㄰-㆏ㇰ-ㇿ㐀-䶿一-鿿가-퟿豈-﫿ｦ-ﾟ]")


PULSE_NAME = re.compile(r"pulse|blink|ping", re.IGNORECASE)


CURSOR_GLYPH = re.compile(r"[_|▀-▟■▮❙❚｜]")


TW_PULSE = re.compile(r"(?<![\w-])animate-(?:ping|pulse)(?![\w-])")


TW_DOT_SIZE = re.compile(r"(?<![\w-])(w|h|size)-(1|1\.5|2|2\.5|3|3\.5|4)(?![\w-])")


REDUCED_MOTION = re.compile(
    r"@media[^{]*prefers-reduced-motion\s*:\s*reduce[^{]*\{", re.IGNORECASE
)


def is_cjk_text(text):
    head = text[:256]
    cjk = len(CJK.findall(head))
    scripted = cjk + len([c for c in head if c.isalpha() and not CJK.match(c)])
    return cjk > 0 and cjk * 2 >= scripted


def is_round_dot(radius, w, h):
    first = (radius or "").strip().lower().split()
    if not first:
        return False
    if first[0].endswith("%"):
        try:
            return float(first[0][:-1]) >= 40
        except ValueError:
            return False
    px = px_length(first[0])
    return px is not None and (px >= 999 or px >= 0.4 * min(w, h))


def shadow_layers(value):
    """(x, y, blur, spread, rgba, inset) per layer of a shadow value; layers it cannot read are skipped."""
    layers = []
    for layer in split_top(value):
        color = COLOR_TOKEN.search(layer)
        rgba = to_rgba(color.group(0)) if color else (0, 0, 0, 1)
        if rgba is None:
            continue
        rest = layer[: color.start()] + " " + layer[color.end() :] if color else layer
        lengths = [px_length(t) for t in re.sub(r"(?i)\binset\b", " ", rest).split()]
        if not 2 <= len(lengths) <= 4 or None in lengths:
            continue
        layers.append(
            (*lengths, *([0.0] * (4 - len(lengths))), rgba, "inset" in layer.lower())
        )
    return layers


def gradient_position(token):
    token = re.sub(r"\s", "", token.lower())
    while token.startswith("calc(") and token.endswith(")"):
        token = token[5:-1]
    match = re.fullmatch(r"(-?[\d.]+)(%|deg|grad|turn)?", token)
    number = safe_float(match.group(1)) if match else None
    if number is None:
        return None
    if number == 0:
        return 0.0
    return (
        number / {"%": 100, "deg": 360, "grad": 400, "turn": 1}[match.group(2)]
        if match.group(2)
        else None
    )


def repeating_gradient_repeats(args, radial):
    """impeccable repeating_gradient_repeats: a ramp from 0 to the full length draws once and is no stripe."""
    stops = split_top(args)
    first_tokens = stops[0].split() if stops else []
    if first_tokens and "var(" in first_tokens[0].lower():
        return True
    first_is_color = bool(first_tokens) and (
        to_rgba(first_tokens[0]) is not None
        or first_tokens[0].lower() in ("transparent", "currentcolor")
    )
    index = 0 if first_is_color else 1
    if len(stops) < index + 2:
        return True
    if radial and index == 1:
        prelude, i = stops[0].lower().split(), 0
        while i < len(prelude):
            if prelude[i] == "at":
                i += 1
                while i < len(prelude) and prelude[i] != "in":
                    i += 1
            elif prelude[i] == "in":
                i += 2
            elif prelude[i] in ("circle", "ellipse", "farthest-corner"):
                i += 1
            else:
                return True
    first, last = stops[index].lower().split(), stops[-1].lower().split()
    if len(last) == 1 and "var(" in last[0]:
        return True
    starts_at_zero = len(first) < 2 or gradient_position(first[1]) == 0.0
    ends_at_full = len(last) == 1 or gradient_position(last[-1]) == 1.0
    return not (starts_at_zero and ends_at_full)
