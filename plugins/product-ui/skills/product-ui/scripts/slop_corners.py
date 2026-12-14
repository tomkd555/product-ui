"""Keyframe motion, and the corners of boxes."""

import re

from slop_css import (
    BOX_SHADOW_DECL,
    KEYFRAME_STEP,
    OPACITY_DECL,
    OPPOSITE,
    PULSE_OFFSET_PROPS,
    PULSE_TRAVEL_MIN_PX,
    SCALE_NAME,
    TRANSFORM_SCALE,
    ZERO_OFFSET,
    block_end,
    decl_map,
    length_px,
    step_translation,
)


def axis_travels(a, b):
    return (
        a is not None
        and b is not None
        and abs(a[1] - b[1]) < 1e-9
        and abs(a[0] - b[0]) >= PULSE_TRAVEL_MIN_PX
    )


def squash(value):
    return "".join(value.split()).lower()


def keyframes_move_or_resize(body):
    """impeccable keyframes_move_or_resize: steps that travel 4px or more, or a height that changes at the same width."""
    translations, sizes, offsets = [], [], []
    for step in KEYFRAME_STEP.finditer(body):
        decls = decl_map(step.group(2))
        moved = step_translation(decls)
        if moved is not None:
            translations.append(moved)
        offsets.append(
            {
                p: " ".join(decls[p].lower().split())
                for p in (*PULSE_OFFSET_PROPS, "width", "height")
                if p in decls
            }
        )
        if "height" in decls:
            sizes.append(
                (
                    squash(decls["height"]),
                    squash(decls["width"]) if "width" in decls else None,
                )
            )
    travels = any(
        axis_travels(a[i], b[i])
        for a in translations
        for b in translations
        for i in range(3)
    )

    def same(x, y):
        px, py = length_px(x), length_px(y)
        return abs(px - py) < 1e-6 if px is not None and py is not None else x == y

    resizes = any(not same(h, sizes[0][0]) for h, _ in sizes) and all(
        (w is None and sizes[0][1] is None)
        or (w is not None and sizes[0][1] is not None and same(w, sizes[0][1]))
        for _, w in sizes
    )

    def offset_px(value):
        return 0.0 if ZERO_OFFSET.fullmatch(value.strip()) else length_px(value)

    def changed(a, b, prop):
        if prop not in a or prop not in b:
            return False
        x, y = offset_px(a[prop]), offset_px(b[prop])
        return (
            abs(x - y) >= PULSE_TRAVEL_MIN_PX
            if x is not None and y is not None
            else a[prop] != b[prop]
        )

    offset_travels = any(
        not (changed(a, b, "width") or changed(a, b, "height"))
        and any(
            changed(a, b, prop) and not changed(a, b, OPPOSITE[prop])
            for prop in PULSE_OFFSET_PROPS
        )
        for a in offsets
        for b in offsets
    )
    return travels or resizes or offset_travels


def scales_on_one_axis(body):
    """Every scale in the keyframes runs along one axis (all scaleX or all scaleY): an eye that blinks, a bar that fills."""
    axis = None
    for step in KEYFRAME_STEP.finditer(body):
        decls = decl_map(step.group(2))
        if decls.get("scale", "none").strip().lower() != "none":
            return False
        for m in SCALE_NAME.finditer(decls.get("transform", "")):
            name = m.group(1).lower()
            if name not in ("scalex", "scaley") or (axis is not None and axis != name):
                return False
            axis = name
    return axis is not None


def collect_pulse_keyframes(body):
    """name -> whether the keyframes pulse: opacity, box-shadow or a scale at any factor, without moving or resizing the box."""
    pulses = {}
    for m in re.finditer(r"@(?:-webkit-)?keyframes\s+([\w-]+)\s*\{", body):
        inner = body[m.end() : block_end(body, m.end()) - 1]
        result = bool(
            OPACITY_DECL.search(inner)
            or BOX_SHADOW_DECL.search(inner)
            or (TRANSFORM_SCALE.search(inner) and not scales_on_one_axis(inner))
        ) and not keyframes_move_or_resize(inner)
        pulses[m.group(1)] = pulses.get(m.group(1), False) or result
    return pulses


SIDE_ACCENT_MIN_RADIUS_PX = 4.0


NOMINAL_CARD_WIDTH_PX = 1000.0


TW_ROUNDED_CLASS = re.compile(
    r"rounded(?:-(tl|tr|br|bl|ss|se|ee|es|t|r|b|l|s|e))?(?:-([a-z0-9-]+|\[[^\]]*\]|\([^)]*\)))?"
)


TW_RADIUS_PX = {
    None: 4.0,
    "sm": 4.0,
    "none": 0.0,
    "xs": 2.0,
    "md": 6.0,
    "lg": 8.0,
    "xl": 12.0,
    "2xl": 16.0,
    "3xl": 24.0,
    "4xl": 32.0,
    "full": 9999.0,
}


TW_CORNER_GROUP = {
    None: (0, (0, 1, 2, 3)),
    "t": (1, (0, 1)),
    "r": (1, (1, 2)),
    "e": (1, (1, 2)),
    "b": (1, (2, 3)),
    "l": (1, (0, 3)),
    "s": (1, (0, 3)),
    "tl": (2, (0,)),
    "ss": (2, (0,)),
    "tr": (2, (1,)),
    "se": (2, (1,)),
    "br": (2, (2,)),
    "ee": (2, (2,)),
    "bl": (2, (3,)),
    "es": (2, (3,)),
}


RADIUS_DECL_ANY = re.compile(
    r"(?<![\w-])(border-radius|border-(?:top-left|top-right|bottom-right|bottom-left|start-start|start-end|end-end|"
    r"end-start)-radius|borderRadius|border(?:TopLeft|TopRight|BottomRight|BottomLeft|StartStart|StartEnd|EndEnd|"
    r"EndStart)Radius)\s*[:=]\s*\{?\s*[\"'`]?([^;}\"'`,<>]+)",
    re.IGNORECASE,
)


LONGHAND_CORNER = {
    "topleft": 0,
    "startstart": 0,
    "topright": 1,
    "startend": 1,
    "bottomright": 2,
    "endend": 2,
    "bottomleft": 3,
    "endstart": 3,
}


STYLESHEET_IMPORT = re.compile(
    r"""\bimport\s+(?:[\w*${},\s]+\s+from\s+)?["'][^"']+\.(?:css|scss|sass|less)["']"""
    r"""|\brequire\(\s*["'][^"']+\.(?:css|scss|sass|less)["']\s*\)|@import\b|@use\s+["'](?!sass:)"""
    r"""|<link\b[^>]*rel\s*=\s*["']?stylesheet|<style\b[^>]*\bsrc\s*=""",
    re.IGNORECASE,
)


STYLE_ATTR = re.compile(
    r"""(?<![\w-])style\s*=\s*(?:"([^"]*)"|'([^']*)')""", re.IGNORECASE
)


class Corners:
    """The corner radii (px) a box declares, [top-left, top-right, bottom-right, bottom-left]; None is a corner that cannot be read."""

    def __init__(self, unknown=False):
        self.declared = unknown
        self.c = [None if unknown else 0.0] * 4

    def set_corner(self, i, px):
        self.declared, self.c[i] = True, px

    def raise_corner(self, i, px):
        self.declared = True
        self.c[i] = (
            max(self.c[i], px) if self.c[i] is not None and px is not None else None
        )

    def raise_to(self, other):
        if other.declared:
            for i in range(4):
                self.raise_corner(i, other.c[i])

    def rounded_away(self, side):
        """Rounded at least 4px on both corners the stripe on side [top, right, bottom, left][side] does not touch; unreadable counts as rounded."""
        if not self.declared:
            return False
        a, b = (
            (self.c[3], self.c[2]),
            (self.c[0], self.c[3]),
            (self.c[0], self.c[1]),
            (self.c[1], self.c[2]),
        )[side]
        return (
            True
            if a is None or b is None
            else a >= SIDE_ACCENT_MIN_RADIUS_PX and b >= SIDE_ACCENT_MIN_RADIUS_PX
        )


def radius_token_px(token):
    match = re.fullmatch(r"([+-]?(?:\d+\.?\d*|\.\d+))([a-z%]*)", token.strip().lower())
    if not match:
        return None
    number, unit = float(match.group(1)), match.group(2)
    if unit == "px":
        return number
    if unit == "%":
        return number / 100 * NOMINAL_CARD_WIDTH_PX
    if unit in ("em", "rem"):
        return number * 16
    return 0.0 if unit == "" and number == 0 else None


def radius_half(text):
    parts = text.split()
    sizes = [radius_token_px(t) for t in parts]
    if not parts or len(parts) > 4 or None in sizes:
        return None
    if len(sizes) == 1:
        return sizes * 4
    if len(sizes) == 2:
        return [sizes[0], sizes[1], sizes[0], sizes[1]]
    return [sizes[0], sizes[1], sizes[2], sizes[1]] if len(sizes) == 3 else sizes


def radius_corners(value):
    """The four corners of a border-radius shorthand; a zero vertical radius squares a corner; None when a token cannot be read."""
    halves = value.split("/")
    horizontal = radius_half(halves[0])
    if horizontal is None:
        return None
    if len(halves) > 1:
        vertical = radius_half(halves[1])
        if vertical is None:
            return None
        horizontal = [0.0 if v <= 0 else h for h, v in zip(horizontal, vertical)]
    return horizontal


def apply_radius_decls(corners, text):
    """Apply each radius declaration in text, in order, to corners."""
    for m in RADIUS_DECL_ANY.finditer(text):
        key = re.sub(r"[-]", "", m.group(1).lower())
        value = re.sub(
            r"\s*!important\s*$", "", m.group(2).strip(), flags=re.IGNORECASE
        ).strip()
        if "-" not in m.group(1) and re.fullmatch(r"-?[\d.]+", value):
            value += "px"  # a bare number in a style object is px
        if key == "borderradius":
            values = radius_corners(value)
            corners.declared = True
            corners.c = list(values) if values is not None else [None] * 4
        else:
            corner = LONGHAND_CORNER[key[len("border") : -len("radius")]]
            parts = value.split()
            first = radius_token_px(parts[0]) if parts else None
            second = radius_token_px(parts[1]) if len(parts) > 1 else None
            corners.set_corner(
                corner,
                0.0 if len(parts) > 1 and second is not None and second <= 0 else first,
            )


def tw_corners(text):
    """The corners a run of Tailwind classes gives a box; a class behind a variant can only raise a corner."""
    base, variants = [], []
    for raw in re.split(r"[\s\"'`{}]+", text):
        token = raw.strip("!")
        bracket = token.find("[")
        colon = token[: len(token) if bracket < 0 else bracket].rfind(":")
        variant, cls = (
            (True, token[colon + 1 :].lstrip("!")) if colon >= 0 else (False, token)
        )
        m = TW_ROUNDED_CLASS.fullmatch(cls)
        if not m:
            continue
        group, indexes = TW_CORNER_GROUP[m.group(1)]
        size = m.group(2)
        if size is None or size in TW_RADIUS_PX:
            px = TW_RADIUS_PX[size]
        elif size.startswith("["):
            px = (
                radius_token_px(size[1:-1].replace("_", " ").split()[0])
                if size[1:-1].strip()
                else None
            )
        else:
            px = None
        (variants if variant else base).append(
            (group, indexes, px) if not variant else (indexes, px)
        )
    corners = Corners()
    for _, indexes, px in sorted(base, key=lambda entry: entry[0]):
        for i in indexes:
            corners.set_corner(i, px)
    for indexes, px in variants:
        for i in indexes:
            corners.raise_corner(i, px)
    return corners


def tag_corners(attrs, unknown=False):
    """Corners a tag declares: its rounded-* classes, then the radius in its style attribute or style object."""
    corners = tw_corners(attrs)
    if unknown and not corners.declared:
        corners = Corners(unknown=True)
    apply_radius_decls(corners, attrs)
    return corners


def has_radius(decls):
    return any(
        p == "border-radius"
        or re.fullmatch(
            r"border-(?:top|bottom|start|end)-(?:left|right|start|end)-radius", p
        )
        for p in decls
    )


def last_compound(selector):
    """Class names and the tag name of the last compound of one selector; None for a pseudo-element or a compound with neither."""
    compound = re.split(r"[\s>+~]+", selector.strip())[-1]
    if "::" in compound:
        return None
    tokens = {"." + c for c in re.findall(r"\.([\w-]+)", compound)}
    tag = re.match(r"[a-zA-Z][\w-]*", compound)
    if tag:
        tokens.add(tag.group(0).lower())
    return tokens or None


def rules_corners(rules, applies):
    """The largest radius, corner by corner, that the rules for which applies(tokens) holds declare."""
    corners = Corners()
    for selector, decls, *_ in rules:
        if not has_radius(decls):
            continue
        if any(
            applies(t) for t in (last_compound(s) for s in selector.split(",")) if t
        ):
            one = Corners()
            apply_radius_decls(one, "".join(f"{p}: {v};" for p, v in decls.items()))
            corners.raise_to(one)
    return corners


DARK_BG = re.compile(
    r"(?<![\w-])background(?:-color)?\s*:\s*(?:#(?:0[0-9a-f]|1[0-9a-f]|2[0-3])[0-9a-f]{4}\b|#[01][0-9a-f]{2}\b"
    r"|rgb\(\s*\d{1,2}\s*,\s*\d{1,2}\s*,\s*\d{1,2}\s*\))",
    re.IGNORECASE,
)


TW_DARK_BG = re.compile(
    r"(?<![\w-])bg-(?:gray|slate|zinc|neutral|stone)-(?:9\d{2}|800)(?![\w-])"
)


ROOT_BLOCK = re.compile(
    r"(?:^|[}\s,;>])(?:body|html|:root)\s*(?:,[^{]*)?\{([^}]*)\}", re.IGNORECASE
)


INLINE_BODY_STYLE = re.compile(r'<body[^>]*\bstyle\s*=\s*"([^"]*)"', re.IGNORECASE)


BG_DECL_ANY = re.compile(
    r"(?<![\w-])background(?:-color)?\s*:\s*([^;{}]+)", re.IGNORECASE
)


CUSTOM_PROP = re.compile(r"(--[\w-]+)\s*:\s*([^;{}]+)")
