"""The markup scanner the pattern, profile, desktop and copy checks share: tags, elements and their slots."""

import re

MARKUP_EXT = {".html", ".htm", ".jsx", ".tsx", ".vue", ".svelte", ".astro"}


EXCLUDE_DIRS = {
    "node_modules",
    "dist",
    "build",
    ".next",
    ".git",
    ".svelte-kit",
    "coverage",
    "scaffold",
}


EXCLUDE_FILE = re.compile(r"\.(test|spec|min|stories)\.", re.IGNORECASE)


OPEN_TAG = re.compile(r"<(?P<name>[A-Za-z][\w.]*)(?=[\s/>])")


ATTR = re.compile(
    r"""(?<![\w:@-])(?P<name>data-pattern(?:-slot|-field)?)\s*=\s*(?:"(?P<d>[^"]*)"|'(?P<s>[^']*)'|\{\s*["'](?P<j>[^"']*)["']\s*\})"""
)


# data-pattern-field={column.label}: the field is known only when the page runs.
DYNAMIC_FIELD = re.compile(r"""(?<![\w:@-])data-pattern-field\s*=\s*\{(?!\s*["'])""")


CONTROL_TAGS = {
    "a",
    "Link",
    "NavLink",
    "RouterLink",
    "router-link",
    "NuxtLink",
    "button",
    "Button",
}


def tag_end(text, start):
    """Index just past the `>` that closes the tag opening at start, skipping quotes and braces."""
    depth, quote, i = 0, None, start + 1
    while i < len(text):
        c = text[i]
        if quote:
            if c == quote:
                quote = None
        elif c in "\"'`":
            quote = c
        elif c == "{":
            depth += 1
        elif c == "}":
            depth = max(0, depth - 1)
        elif c == ">" and depth == 0:
            return i + 1
        i += 1
    return len(text)


def element_end(text, name, open_start, open_end):
    """Index just past the element's closing tag, counting only tags of the same name."""
    if text[open_end - 2] == "/":
        return open_end
    depth, i = 1, open_end
    pattern = re.compile(r"<(/?)" + re.escape(name) + r"(?=[\s/>])")
    while depth:
        m = pattern.search(text, i)
        if not m:
            return len(text)
        end = tag_end(text, m.start())
        if m.group(1):
            depth -= 1
        elif text[end - 2] != "/":
            depth += 1
        i = end
    return i


def scan(text):
    """Every element that carries a pattern attribute, or is a link or a control: dicts with
    name, start, open_end, end, pattern, slot, field."""
    els = []
    for m in OPEN_TAG.finditer(text):
        name = m.group("name")
        end_open = tag_end(text, m.start())
        attrs = {}
        for a in ATTR.finditer(text, m.start(), end_open):
            attrs[a.group("name")] = a.group("d") or a.group("s") or a.group("j") or ""
        if not attrs and name not in CONTROL_TAGS:
            continue
        els.append(
            {
                "name": name,
                "start": m.start(),
                "open_end": end_open,
                "end": element_end(text, name, m.start(), end_open),
                "pattern": attrs.get("data-pattern"),
                "slot": attrs.get("data-pattern-slot"),
                "field": attrs.get("data-pattern-field"),
                "field_dynamic": bool(DYNAMIC_FIELD.search(text, m.start(), end_open)),
            }
        )
    return els


def owner(el, roots):
    """The nearest pattern root strictly around el (el itself never owns its own slot)."""
    best = None
    for r in roots:
        if r is el:
            continue
        if r["start"] < el["start"] < r["end"] and (
            best is None or r["start"] > best["start"]
        ):
            best = r
    return best


def line_of(text, index):
    return text.count("\n", 0, index) + 1
