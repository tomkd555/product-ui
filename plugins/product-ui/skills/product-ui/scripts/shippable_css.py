"""The stylesheets ST7 resolves sizes against, and the string segments of a script."""

import os
import re
from pathlib import Path

from shippable_patterns import (
    COMPOUND,
    CSS_COMMENT,
    CUSTOM_DECL,
    FONT_SIZE_DECL,
    HELPER_PROPS,
    HREF,
    IMPORTANT,
    LABEL_PROPS,
    LENGTH,
    LINK_OR_STYLE,
    MEDIA_PRELUDE,
    PRINT_TYPE,
    REL_STYLESHEET,
    ROOT_SELECTORS,
    SKIP_DIRS,
    SKIP_PATTERNS,
    STYLE_BODY,
    THEME_NAMES,
    TOOLTIP_SOURCES,
    UNREADABLE_SELECTOR,
)
from shippable_text import (
    NOTICE_KEY,
    Rule,
    Seg,
    blank,
    is_catalog_path,
    line_of,
)
from ts_strings import catalog_entries, script_entries


def parse_selector(selector):
    """A descendant chain of (tag, ids, classes), or None where the resolver stops.

    A selector the resolver cannot read matches nothing, because a guess misleads:
    reading `.a > .b` as a descendant chain reports a grandchild the rule never
    reaches. ST10 and --dom are what see those rules.
    """
    if UNREADABLE_SELECTOR.search(selector):
        return None
    chain = []
    for part in selector.split():
        match = COMPOUND.match(part)
        if not match:
            return None
        rest = match.group("rest") or ""
        chain.append(
            (
                (match.group("tag") or "").lower(),
                tuple(found[1:] for found in re.findall(r"#[\w-]+", rest)),
                frozenset(found[1:] for found in re.findall(r"\.[\w-]+", rest)),
            )
        )
    return chain or None


def compound_matches(compound, frame):
    tag, ids, classes = compound
    if tag and tag != frame["tag"]:
        return False
    if any(one != frame["id"] for one in ids):
        return False
    return classes <= frame["classes"]


def selector_matches(chain, stack):
    """The last compound matches the element, the rest match ancestors in order."""
    if not compound_matches(chain[-1], stack[-1]):
        return False
    need = list(chain[:-1])
    for frame in stack[:-1]:
        if need and compound_matches(need[0], frame):
            need.pop(0)
    return not need


def print_only(prelude):
    """@media print and nothing else. `@media screen, print` still lands on a screen."""
    match = MEDIA_PRELUDE.match(prelude.strip())
    if not match:
        return False
    queries = match.group(1).split(",")
    return len(queries) == 1 and bool(PRINT_TYPE.search(queries[0]))


def css_blocks(text):
    """(prelude stack, declaration text, its offset) for every block in a stylesheet."""
    stack, out, start, index = [], [], 0, 0
    while index < len(text):
        char = text[index]
        if char == "{":
            stack.append(text[start:index].strip())
            index += 1
            start = index
        elif char == "}":
            out.append((tuple(stack), text[start:index], start))
            if stack:
                stack.pop()
            index += 1
            start = index
        else:
            index += 1
    return out


class Cascade:
    """The stylesheets behind one file: its rules, its custom properties, its root."""

    def __init__(self):
        self.rules = []
        self.custom = {}
        self.root_px = 16.0
        self.order = 0

    def read(self, text):
        text = CSS_COMMENT.sub(blank, text)
        for preludes, decls, offset in css_blocks(text):
            if any(print_only(prelude) for prelude in preludes):
                continue
            selector = preludes[-1] if preludes else ""
            if selector.startswith("@"):
                selector = ""
            if selector in ROOT_SELECTORS or any(
                p.lower().startswith("@theme") for p in preludes
            ):
                for name, value in CUSTOM_DECL.findall(decls):
                    self.custom.setdefault(name, value.strip())
            for match in FONT_SIZE_DECL.finditer(decls):
                self.add_rule(selector, match.group(1).strip())
        return self

    def add_rule(self, selector, value):
        for one in selector.split(","):
            one = one.strip()
            if one in ROOT_SELECTORS:
                plain = LENGTH.match(IMPORTANT.sub("", value).strip().lower())
                if plain and (plain.group(2) or "px").lower() == "px":
                    self.root_px = float(plain.group(1))
            chain = parse_selector(one) if one else None
            if chain:
                self.rules.append(
                    Rule(one, chain, value, bool(IMPORTANT.search(value)), self.order)
                )
                self.order += 1

    def best(self, stack):
        """The winning rule for the element on top of the stack, or None."""
        matched = [rule for rule in self.rules if selector_matches(rule.chain, stack)]
        return max(matched, key=lambda rule: rule.rank) if matched else None


def find_theme(root):
    """theme.css or tokens.css beneath the path, then up to four directories above."""
    base = Path(root).resolve()
    if base.is_file():
        base = base.parent
    for parent, dirs, names in os.walk(base):
        dirs[:] = [name for name in dirs if name not in SKIP_DIRS]
        for name in THEME_NAMES:
            if name in names:
                return Path(parent) / name
    for _ in range(4):
        if base.parent == base:
            break
        base = base.parent
        for name in THEME_NAMES:
            if (base / name).is_file():
                return base / name
    return None


def read_css(path):
    try:
        return Path(path).read_text(encoding="utf-8", errors="replace")
    except OSError:
        # A stylesheet that will not open leaves its elements inheriting, by design.
        return ""


def stylesheets(path, raw, theme, extra_css):
    """(text, line offset, is a <style> block in this file) in cascade order."""
    sheets, seen = [], set()
    for match in LINK_OR_STYLE.finditer(raw):
        chunk = match.group(0)
        if chunk[:6].lower() == "<style":
            body = STYLE_BODY.match(chunk)
            if body:
                sheets.append(
                    (
                        body.group(1),
                        line_of(raw, match.start() + body.start(1)) - 1,
                        True,
                    )
                )
            continue
        if not REL_STYLESHEET.search(chunk):
            continue
        href = HREF.search(chunk)
        link = (href.group(1) or href.group(2)) if href else ""
        if not link or re.match(r"[a-z]+:|//", link, re.IGNORECASE):
            continue
        target = path.parent / link.split("?")[0].split("#")[0]
        # The file scope excludes *.min.*, so the cascade excludes a minified
        # vendor sheet too.
        if not target.is_file() or any(p in target.name for p in SKIP_PATTERNS):
            continue
        resolved = target.resolve()
        if resolved not in seen:
            seen.add(resolved)
            sheets.append((read_css(resolved), 0, False))
    for extra in ([theme] if theme else []) + list(extra_css):
        resolved = Path(extra).resolve()
        if resolved.is_file() and resolved not in seen:
            seen.add(resolved)
            sheets.append((read_css(resolved), 0, False))
    return sheets


def script_segments(raw, path):
    """Segs from a script or catalog file, read through ts_strings.

    The source is the last key segment, lower-cased, where ST3 and ST4 know it as a
    label, helper or tooltip prop; otherwise it is the entry's kind.
    """
    is_catalog = is_catalog_path(path)
    if Path(path).suffix.lower() == ".json" and not is_catalog:
        return []
    entries = catalog_entries(raw, str(path)) if is_catalog else script_entries(raw)
    known = LABEL_PROPS | HELPER_PROPS | TOOLTIP_SOURCES
    segs = []
    for entry in entries:
        last = re.split(r"[.]", entry.key)[-1].lower() if entry.key else ""
        segs.append(
            Seg(
                entry.text,
                entry.line,
                entry.offset,
                last if last in known else entry.kind,
                heading=entry.kind == "heading" and last not in HELPER_PROPS,
                notice=bool(NOTICE_KEY.search(entry.key or "")),
            )
        )
    return segs
