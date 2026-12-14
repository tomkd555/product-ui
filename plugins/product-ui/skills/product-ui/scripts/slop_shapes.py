"""Polygons, washes, side accents and infinite animations."""

import re

from slop_corners import (
    STYLESHEET_IMPORT,
    Corners,
    apply_radius_decls,
    has_radius,
    last_compound,
    rules_corners,
    tag_corners,
)
from slop_css import decl_scope, parse_decls, px_length, split_top
from slop_files import has_token, safe_float
from slop_generated_patterns import (
    ACCENT_CSS,
    ACCENT_TW,
    ATTR,
    MARQUEE_TAG,
    ROUNDED_ANY,
    ROUNDED_NONE,
    SAFE_ELEMENT,
    SAFE_TAGS,
    SCALE_OR_OPACITY,
    SIDE_TAB_CSS,
    SIDE_TAB_INLINE,
    SIDE_TAB_INLINE_WIDTH,
    SIDE_TAB_JS,
    SIDE_TAB_TW,
    SIDE_TAB_WIDTH,
    TRANSLATE_X_PCT,
    infinite_animation_names,
    is_neutral_border,
    is_round_dot,
)
from slop_markup import class_tokens
from slop_patterns import CLASS_ATTR
from slop_style_checks import _num


def polygon_vertices(points):
    """(x, y) strings per vertex, or None when a vertex is not two coordinates; a leading fill rule is skipped."""
    vertices = []
    for i, point in enumerate(points):
        coords = split_top(
            re.sub(r"\s+", " ", point), " "
        )  # a calc() or var() vertex stays whole
        if i == 0 and len(coords) == 1 and coords[0].lower() in ("nonzero", "evenodd"):
            continue
        if len(coords) != 2:
            return None
        vertices.append(tuple(coords))
    return vertices


def polygon_is_zigzag(points):
    """Vertices take two to four values on one axis and step evenly along the other, swinging like teeth."""
    vertices = polygon_vertices(points)
    if not vertices or len(vertices) < 3:
        return False
    xs, ys = [], []
    for x, y in vertices:
        pair = []
        for c in (x, y):
            m = re.fullmatch(r"(-?[\d.]+)([a-z%]*)", c.lower())
            number = safe_float(m.group(1)) if m else None
            if number is None:
                return False
            pair.append((number, "" if number == 0 else m.group(2)))
        xs.append(pair[0])
        ys.append(pair[1])
    if len({u for _, u in xs if u}) > 1 or len({u for _, u in ys if u}) > 1:
        return False

    def distinct(v):
        out = []
        for n, _ in v:
            if not any(abs(o - n) < 0.01 for o in out):
                out.append(n)
        return sorted(out)

    def even_steps(d):
        if len(d) < 3:
            return False
        step = d[1] - d[0]
        return step > 0 and all(
            abs((d[i + 1] - d[i]) - step) <= 0.5 for i in range(len(d) - 1)
        )

    def teeth(along, step, across):
        n, swings, last = len(along), 0, None
        for i in range(n):
            j = (i + 1) % n
            if abs(abs(along[j] - along[i]) - step) > 0.5:
                last = None
                continue
            swing = across[j] - across[i]
            if abs(swing) < 0.01:
                continue
            if last is not None and (
                (last > 0) == (swing > 0) or abs(abs(last) - abs(swing)) > 0.5
            ):
                return False
            last, swings = swing, swings + 1
        return swings >= 3

    dx, dy = distinct(xs), distinct(ys)
    xv, yv = [n for n, _ in xs], [n for n, _ in ys]
    return (2 <= len(dx) <= 4 and even_steps(dy) and teeth(yv, dy[1] - dy[0], xv)) or (
        2 <= len(dy) <= 4 and even_steps(dx) and teeth(xv, dx[1] - dx[0], yv)
    )


def image_source_missing(attrs, path=""):
    """impeccable image_source_is_missing: no src or srcset attribute carries a value."""
    if re.search(r"\{\s*\.\.\.", attrs):
        return False
    if path.endswith((".svelte", ".astro")) and re.search(
        r"\{\s*(?:src|srcset)\s*\}", attrs
    ):
        return False  # the shorthand {src} binds the attribute
    for match in ATTR.finditer(attrs):
        name, value = match.group(1), match.group(2)
        base = name.lower().split(".")[0]
        if path.endswith(".vue") and base == "v-bind":
            return False  # v-bind="object" binds attributes the scan cannot see
        if not (base in ("src", "srcset") or re.search(r"[:-](?:src|srcset)$", base)):
            continue
        if ":" in base:
            return False
        if value is not None and (
            value.startswith("{") or value.strip("\"'").strip() not in ("", "#")
        ):
            return False
    return True


def alpha_of(args):
    """Alpha written in the arguments of an rgb() or hsl() call; 1 when it has none."""
    if "/" in args:
        token = args.split("/", 1)[1]
    else:
        parts = args.split(",")
        token = parts[3] if len(parts) > 3 else ""
    try:
        return _num(token) if token.strip() else 1.0
    except ValueError:
        return 1.0


def wash_alphas(gradient):
    alphas = [
        alpha_of(m.group(1))
        for m in re.finditer(r"(?:rgba?|hsla?)\(([^)]*)\)", gradient, re.IGNORECASE)
    ]
    stripped = re.sub(r"(?:rgba?|hsla?)\([^)]*\)", "", gradient, flags=re.IGNORECASE)
    for digits in re.findall(r"#([0-9a-fA-F]{3,8})\b", stripped):
        if len(digits) == 4:
            alphas.append(int(digits[3] * 2, 16) / 255)
        elif len(digits) == 8:
            alphas.append(int(digits[6:], 16) / 255)
        else:
            alphas.append(1.0)
    if re.search(
        r"\b(?:white|black|ivory|beige|linen|snow|cream)\b", stripped, re.IGNORECASE
    ):
        alphas.append(1.0)
    if re.search(r"(?<![\w-])transparent(?![\w-])", stripped, re.IGNORECASE):
        alphas.append(0.0)  # a fade to transparent is a scrim, not a wash
    return alphas


def literal_classes(attrs):
    """Class names a tag spells out, or None when a class expression hides some."""
    found = CLASS_ATTR.search(attrs)
    if not found:
        return []
    rest = attrs[found.end() :]
    if rest[:1] in ('"', "'"):
        return class_tokens(attrs)
    lone = re.match(r"\{\s*([\"'`])([^\"'`{}$]*)\1\s*\}", rest)
    return lone.group(2).split() if lone else None


class SideAccents:
    """S19 on accent borders on one side of a card, and S20 on borders of rounded elements, in one file."""

    def __init__(self, path, body, rules, tags, rep, at):
        self.path, self.body, self.rules, self.rep, self.at = path, body, rules, rep, at
        self.rel = path
        self.sheet_declares = any(has_radius(r[1]) for r in rules)
        self.imports_sheet = bool(STYLESHEET_IMPORT.search(body))
        self.style_spans = [
            (m.start(), m.end())
            for m in re.finditer(
                r"<style\b[^>]*>.*?</style\s*>", body, re.DOTALL | re.IGNORECASE
            )
        ]
        self.markup_tags = [
            (offset, offset + 1 + len(name) + len(attrs) + 1, name, attrs)
            for offset, name, attrs in tags
            if name != "@apply"
        ]
        self.accent_boxes = set()

    def in_stylesheet(self, idx):
        return self.path.endswith(".css") or any(
            a <= idx < b for a, b in self.style_spans
        )

    def enclosing_tag(self, idx):
        found = [t for t in self.markup_tags if t[0] <= idx < t[1]]
        return found[-1] if found else None

    def rule_around(self, idx):
        found = [r for r in self.rules if r[3] < idx < r[4]]
        return found[-1] if found else None

    def markup_known_square(self, name, attrs, side):
        """A tag known square: it squares itself off, or the file's stylesheets cannot round the classes it carries."""
        if not self.sheet_declares and not self.imports_sheet:
            return True
        own = tag_corners(attrs, unknown=True)
        if own.declared and not own.rounded_away(side):
            return True
        if self.imports_sheet or re.search(r"(?:^|\s)css\s*=", attrs):
            return False
        classes = literal_classes(attrs)
        if classes is None:
            return False
        tag_type = None if name[:1].isupper() or "." in name else name.lower()
        return not rules_corners(
            self.rules,
            lambda t: all(
                (c in {"." + k for k in classes})
                if c.startswith(".")
                else c == tag_type
                for c in t
            ),
        ).rounded_away(side)

    def stylesheet_known_square(self, idx, side):
        """A declaration in a rule is known square when no rule tied to its box rounds the corners away from the stripe."""
        own = self.rule_around(idx)
        if own is None:
            return True
        mine = [t for t in (last_compound(s) for s in own[0].split(",")) if t]
        return not rules_corners(
            self.rules, lambda t: any(t <= m or m <= t for m in mine)
        ).rounded_away(side)

    def accent(self, kind, idx, side, key, message, corners, tag=None, utility=False):
        """Add one S19 per element when the box it sits on is rounded."""
        if key in self.accent_boxes:
            return
        if corners.rounded_away(side):
            ok = True
        elif tag is not None and not self.in_stylesheet(idx):
            ok = not self.markup_known_square(tag[2], tag[3], side)
        elif self.in_stylesheet(idx):
            ok = utility or not self.stylesheet_known_square(idx, side)
        else:
            ok = False
        if ok and self.rep.add("WARN", "S19", self.rel, self.at(idx), message):
            self.accent_boxes.add(key)

    def check_tags(self, tags):
        """S19 on Tailwind side borders, S20 on accent borders of rounded tags."""
        for offset, name, attrs in tags:
            rounded = bool(ROUNDED_ANY.search(ROUNDED_NONE.sub("", attrs)))
            if name.lower() not in SAFE_TAGS:
                for m in SIDE_TAB_TW.finditer(attrs):
                    if int(m.group(1)) >= (2 if rounded else 4):
                        tag = None if name == "@apply" else (offset, 0, name, attrs)
                        self.accent(
                            "tw",
                            offset,
                            3 if m.group(0)[7] in "ls" else 1,
                            ("tag", offset),
                            f"{m.group(0)} is a thick accent border on one side of a card; "
                            "drop it or use a subtler accent",
                            tag_corners(attrs),
                            tag,
                            utility=True,
                        )
            if rounded and not has_token(attrs, "animate-spin"):
                for m in (m for m in ACCENT_TW.finditer(attrs) if int(m.group(1)) >= 1):
                    self.rep.add(
                        "WARN",
                        "S20",
                        self.rel,
                        self.at(offset),
                        f"{m.group(0)} on a rounded element; the border clashes with the corners, "
                        "so drop the border or the radius",
                    )

    def check_declarations(self, line_text):
        """S19 on side borders declared in CSS, inline styles and scripts."""
        body = self.body
        for pattern in (
            SIDE_TAB_CSS,
            SIDE_TAB_WIDTH,
            SIDE_TAB_INLINE,
            SIDE_TAB_INLINE_WIDTH,
            SIDE_TAB_JS,
        ):
            for m in pattern.finditer(body):
                if pattern is SIDE_TAB_CSS and is_neutral_border(m.group(0)):
                    continue
                if SAFE_ELEMENT.search(line_text(m.start())):
                    continue
                scope = decl_scope(body, m.start())
                rounded = bool(re.search(r"border-radius", scope, re.IGNORECASE))
                if int(m.group(1)) < (2 if rounded and pattern is SIDE_TAB_CSS else 3):
                    continue
                side = 3 if re.search(r"left|start", m.group(0), re.IGNORECASE) else 1
                tag = self.enclosing_tag(m.start())
                if tag is not None:
                    key, corners = ("tag", tag[0]), tag_corners(tag[3])
                else:
                    open_brace = body.rfind("{", 0, m.start())
                    key, corners = ("block", open_brace), Corners()
                    apply_radius_decls(corners, scope)
                self.accent(
                    "decl",
                    m.start(),
                    side,
                    key,
                    f"{m.group(0).strip()} is a thick accent border on one side of a card; "
                    "drop it or use a subtler accent",
                    corners,
                    tag,
                )


def check_rounded_accent_css(body, rep, rel, at):
    """S20 on a CSS accent border of 3px or more on a rounded element."""
    for m in ACCENT_CSS.finditer(body):
        radius = re.search(
            r"border-radius\s*:\s*([^;}]+)", decl_scope(body, m.start()), re.IGNORECASE
        )
        if (
            int(m.group(1)) >= 3
            and radius
            and radius.group(1).strip().lower() not in ("0", "0px", "none")
        ):
            rep.add(
                "WARN",
                "S20",
                rel,
                at(m.start()),
                f"{m.group(0)} on a rounded element; the border clashes with the corners, "
                "so drop the border or the radius",
            )


def toggles_visibility(kf):
    """impeccable keyframes_toggle_visibility: opacity down to 0.15 or visibility hidden, and nothing else but easing."""
    toggles = False
    for step in re.finditer(r"\{([^{}]*)\}", kf):
        for prop, value in parse_decls(step.group(1)).items():
            if prop == "opacity":
                lead = re.match(r"\s*[-+]?(?:\d+\.?\d*|\.\d+)", value)
                toggles = toggles or (float(lead.group(0)) <= 0.15 if lead else True)
            elif prop == "visibility":
                toggles = toggles or "hidden" in value.lower()
            elif prop != "animation-timing-function":
                return False
    return toggles


def check_infinite_animations(keyframes, body, rep, rel, at, live_rules):
    """S29 on marquees and S22 on blinking boxes; return the declarations of each selector, merged, for S18."""
    marquee_names = set()
    for name, kf in keyframes.items():
        pct = [
            f
            for f in (safe_float(p) for p in TRANSLATE_X_PCT.findall(kf))
            if f is not None
        ]
        if pct and not (len(pct) == 1 and SCALE_OR_OPACITY.search(kf)):
            if (max(pct) - min(pct) if len(pct) > 1 else abs(pct[0])) >= 20:
                marquee_names.add(name)

    for m in MARQUEE_TAG.finditer(body):
        rep.add(
            "WARN",
            "S29",
            rel,
            at(m.start()),
            "<marquee> element; auto-scrolling content hides half of itself, so let readers move at their own pace",
        )
    seen, pulse_merged = set(), {}
    for selector, decls, offset, *_ in live_rules:
        width = px_length(decls.get("width", decls.get("inline-size", "")))
        height = px_length(decls.get("height", decls.get("block-size", "")))
        sized = width is not None and height is not None
        round_dot = sized and is_round_dot(
            decls.get("border-radius", ""), width, height
        )
        for part in selector.split(","):
            if part.strip():
                merged = pulse_merged.setdefault(part.strip(), (offset, {}))
                merged[1].update(decls)
        for name in infinite_animation_names(decls):
            if name in marquee_names and (selector, name) not in seen:
                seen.add((selector, name))
                rep.add(
                    "WARN",
                    "S29",
                    rel,
                    at(offset),
                    f"{selector}: infinite horizontal loop animation {name!r}; "
                    "auto-scrolling content hides half of itself",
                )
            if (
                name in keyframes
                and toggles_visibility(keyframes[name])
                and sized
                and not round_dot
            ):
                vertical = 1 <= width <= 24 and 6 <= height <= 48 and height >= width
                underscore = 1 <= height <= 6 and 4 <= width <= 24
                if vertical or underscore:
                    rep.add(
                        "WARN",
                        "S22",
                        rel,
                        at(offset),
                        f"{selector}: a {width:g}x{height:g}px box blinks like a text cursor; "
                        "real fields draw their own caret",
                    )
    return pulse_merged
