"""Reading the strings of markup, catalogues and scripts."""

import html
import re

from copy_patterns import (
    ARIA_HIDDEN,
    ATTR_KIND,
    ATTR_TEXT,
    BLOCK_EDGE,
    BREADCRUMB,
    BUTTON_LABEL,
    CATALOG_DIRS,
    CLASS_ATTR,
    COMMENT,
    COMPONENT_KIND,
    ELEMENT_ID,
    EXCLUDED_ROLES,
    EXCLUDED_TAGS,
    HEADING,
    HIDDEN_BLOCKS,
    HIDDEN_CLASS,
    INLINE_TAGS,
    LABEL_FOR,
    NAV_OPEN,
    NAV_SKIP_KINDS,
    OPTION_CONTROL,
    OPTION_TYPE,
    PARAGRAPH,
    PARAGRAPH_CHILD,
    PROP,
    PROP_KIND,
    SCRIPT_TEXT,
    SVG_BLOCK,
    TAG,
    TAG_KIND,
    TAG_TOKEN,
    TEMPLATE_BLOCK,
    TEXT_ELEMENT,
    TOAST,
    VOID_TAGS,
    Str,
    nav_key,
)
from ts_strings import (
    catalog_entries,
    component_entries,
    line_of,
    looks_like_copy,
    script_entries,
)


def nav_spans(body, opener=NAV_OPEN, skip_breadcrumb=True):
    """Spans of the blocks `opener` opens, each closed at the tag that pairs with its opening one."""
    spans = []
    for match in opener.finditer(body):
        if match.group(0).endswith("/>"):
            continue
        tag = match.group("tag") or match.group("role")
        depth, end = 0, len(body)
        for step in re.finditer(rf"<(/?){tag}\b", body[match.start() :]):
            depth += -1 if step.group(1) else 1
            if depth == 0:
                end = match.start() + step.end()
                break
        # The breadcrumb mark sits on the block's own tag or on its first child's.
        if not skip_breadcrumb or not BREADCRUMB.search(
            "".join(body[match.start() : end].split(">", 2)[:2])
        ):
            spans.append((match.start(), end))
    return spans


def tag_end(body, start):
    """Index of the `>` that closes the tag whose attributes begin at `start`."""
    depth, quote = 0, None
    for index in range(start, len(body)):
        char = body[index]
        if quote:
            quote = None if char == quote else quote
        elif depth == 0 and char in "\"'":
            quote = char
        elif char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
        elif char == ">" and depth <= 0:
            return index
    return len(body)


def component_props(body, path):
    """Strs for the text props of capitalised components, and the offsets of their `title`s."""
    found, titles, seen = [], set(), set()
    for tag in re.finditer(r"<[A-Z][A-Za-z0-9.]*", body):
        for prop in PROP.finditer(body, tag.end(), tag_end(body, tag.end())):
            at = prop.start("name")
            text = next(
                (
                    prop.group(g)
                    for g in ("d", "s", "jd", "js")
                    if prop.group(g) is not None
                ),
                "",
            )
            if at in seen or not looks_like_copy(text):
                continue
            seen.add(at)
            if prop.group("name") == "title":
                titles.add(at)
            kind = PROP_KIND.get(prop.group("name"), "prose")
            if prop.group("name") == "label" and tag.group(0)[1:] in BUTTON_LABEL:
                kind = "button"
            found.append(Str(text, kind, path, line_of(body, at), offset=at))
    return found, titles


def blank(match):
    """The match as spaces, newlines kept: offsets and lines stay those of the file."""
    return re.sub(r"[^\n]", " ", match.group(0))


def prepare_markup(body, path):
    """`body` with head, title, script, style, noscript, template and comments blanked, each svg as `<svg/>`."""
    for pattern in HIDDEN_BLOCKS:
        body = pattern.sub(blank, body)
    body = SVG_BLOCK.sub(
        lambda m: "<svg/>" + re.sub(r"[^\n]", " ", m.group(0)[6:]), body
    )
    if not path.lower().endswith(".vue"):
        body = TEMPLATE_BLOCK.sub(blank, body)
    return COMMENT.sub(blank, body)


def excluded_open(tag, attrs):
    """True when an opening tag starts a container the reader does not meet on screen."""
    if (
        tag in EXCLUDED_TAGS
        or EXCLUDED_ROLES.search(attrs)
        or ARIA_HIDDEN.search(attrs)
    ):
        return True
    klass = CLASS_ATTR.search(attrs)
    if klass:
        tokens = (klass.group(1) or klass.group(2) or klass.group(3) or "").split()
        if any(HIDDEN_CLASS.fullmatch(token) for token in tokens):
            return True
        attrs = attrs[: klass.start()] + attrs[klass.end() :]
    attrs = re.sub(r"\"[^\"]*\"|'[^']*'", '""', attrs)
    return bool(re.search(r"(?<![\w-])hidden(?![\w-])(?!\s*=\s*\{\s*false)", attrs))


def container_flags(body, offsets):
    """Map each offset to (inside an excluded container, inside a button), in one pass over the tags."""
    wanted = sorted(set(offsets))
    flags, stack, bad, button, index = {}, [], 0, 0, 0
    for token in TAG_TOKEN.finditer(body):
        while index < len(wanted) and wanted[index] < token.start():
            flags[wanted[index]] = (bad > 0, button > 0)
            index += 1
        tag = token.group("tag").lower()
        if token.group("close"):
            if any(entry[0] == tag for entry in stack):
                while stack:
                    name, was_bad, was_button = stack.pop()
                    bad, button = bad - was_bad, button - was_button
                    if name == tag:
                        break
        elif not token.group("self") and tag not in VOID_TAGS:
            attrs = token.group("attrs")
            is_bad = excluded_open(tag, attrs)
            is_button = tag == "button" or bool(
                re.search(r"role\s*=\s*[\"']button[\"']", attrs)
            )
            stack.append((tag, is_bad, is_button))
            bad, button = bad + is_bad, button + is_button
    for offset in wanted[index:]:
        flags[offset] = (bad > 0, button > 0)
    return flags


def option_ids(body):
    """The ids of the checkbox and radio controls in `body`."""
    found = set()
    for control in OPTION_CONTROL.finditer(body):
        attrs = control.group("attrs")
        if control.group("tag") == "input" and not OPTION_TYPE.search(attrs):
            continue
        ident = ELEMENT_ID.search(attrs)
        if ident:
            found.add(ident.group("id"))
    return found


def alone_in_block(body, start, end):
    """True when the element at body[start:end] is all the text of its nearest block."""
    before = body[max(0, start - 1500) : start]
    edges = list(BLOCK_EDGE.finditer(before))
    if edges:
        cut = before.find(">", edges[-1].end())
        before = before[cut + 1 :] if cut >= 0 else ""
    after_at = body.find(">", end) + 1
    after = body[after_at : after_at + 1500]
    edge = BLOCK_EDGE.search(after)
    after = after[: edge.start()] if edge else after
    return not html.unescape(TAG.sub("", before + after)).strip()


def heading_text(inner):
    """The text content of a heading, its inline children included."""
    return " ".join(html.unescape(TAG.sub("", inner)).split())


def read_headings(body):
    """(headings, starts): the (start, end, tag, text, content offset) of each heading with no
    script expression in it, and the start of every tag read."""
    found, starts = [], set()
    for match in HEADING.finditer(body):
        if "{" in match.group("inner"):
            continue
        starts.add(match.start())
        text = heading_text(match.group("inner"))
        found.append(
            (
                match.start(),
                match.end(),
                match.group("tag").lower(),
                text,
                match.start("inner"),
            )
        )
    return found, starts


def heading_strings(headings, body, path, flags, in_nav, in_quote):
    """The strings of the headings that read as copy."""
    found = []
    for start, _, _, text, offset in headings:
        if looks_like_copy(text):
            found.append(
                Str(
                    text,
                    "heading",
                    path,
                    line_of(body, start),
                    nav=in_nav(start),
                    offset=offset,
                    testimonial=in_quote(start),
                    hidden=flags[start][0],
                )
            )
    return found


def read_paragraphs(body):
    """The paragraphs whose own text is a sentence: (start, end, text, offset)."""
    paragraphs = []
    for match in PARAGRAPH.finditer(body):
        inner = match.group("inner")
        if (
            "<" not in inner
            or "{" in inner
            or TAG.search(PARAGRAPH_CHILD.sub("", inner))
        ):
            continue
        text = heading_text(inner)
        # The sentence is the paragraph's own text: a paragraph that only wraps a link is that link.
        if (
            looks_like_copy(text)
            and TAG.sub("", re.sub(r"(?s)<a\b.*?</a\s*>", "", inner)).strip()
        ):
            paragraphs.append((match.start(), match.end(), text, match.start("inner")))
    return paragraphs


def copy_elements(read, heading_spans, body, headings):
    """The text elements outside the headings and paragraphs read above, and the container flags of each."""

    def heading_child(match):
        """An inline element inside a heading or a paragraph read above: its text is part of that string."""
        return match.group("tag").lower() in INLINE_TAGS and any(
            start < match.start() < end for start, end in heading_spans
        )

    elements = [
        match
        for match in TEXT_ELEMENT.finditer(body)
        if match.start() not in read
        and looks_like_copy(match.group("text"))
        and not SCRIPT_TEXT.search(match.group("text"))
        and not heading_child(match)
    ]
    flags = container_flags(
        body,
        [head[0] for head in headings]
        + [
            match.start()
            for match in elements
            if (
                COMPONENT_KIND.get(match.group("tag"))
                or TAG_KIND.get(match.group("tag").lower())
            )
            in ("heading", "label")
        ],
    )
    return elements, flags


def element_kind(tag, attrs, flags, match, options, body):
    """The kind of a text element, whether it is hidden, and whether it names an option."""
    kind = COMPONENT_KIND.get(tag) or TAG_KIND.get(tag.lower())
    if kind is None:
        if re.search(r"role\s*=\s*[\"']button[\"']", attrs):
            kind = "button"
        elif re.search(r"role\s*=\s*[\"']alert[\"']", attrs):
            kind = "error"
        else:
            kind = "prose"
    hidden, in_button = flags.get(match.start(), (False, False))
    option = tag.lower() in ("th", "tablehead", "tableheadercell")
    if kind == "label":
        if in_button:
            kind = "button"
        else:
            target = LABEL_FOR.search(attrs)
            option = (
                option
                or bool(target and target.group("id") in options)
                or any(
                    control.group("tag") == "input"
                    and OPTION_TYPE.search(control.group("attrs"))
                    for control in OPTION_CONTROL.finditer(
                        body, match.start(), match.end()
                    )
                )
            )
    return kind, hidden, option


def collect_attribute_strings(body, path, found):
    """Add the strings of component props, text attributes and toasts to found."""
    props, titles = component_props(body, path)
    found.extend(props)
    for match in ATTR_TEXT.finditer(body):
        text = match.group("text")
        if not looks_like_copy(text) or match.start() in titles:
            continue
        found.append(
            Str(
                text,
                ATTR_KIND[match.group("name")],
                path,
                line_of(body, match.start()),
                offset=match.start("text"),
            )
        )

    for match in TOAST.finditer(body):
        text = match.group("d") or match.group("s") or match.group("t") or ""
        if looks_like_copy(text):
            found.append(
                Str(
                    text,
                    "prose",
                    path,
                    line_of(body, match.start()),
                    offset=match.start(),
                )
            )


def entry_str(entry, path):
    """The Str for one ts_strings entry; the key decides the navigation mark."""
    key = entry.key or ""
    return Str(
        entry.text,
        entry.kind,
        path,
        entry.line,
        key=entry.key,
        nav=bool(key) and nav_key(key) and entry.kind not in NAV_SKIP_KINDS,
        offset=entry.offset,
        testimonial="testimonial" in key.lower(),
    )


def extract_catalog(body, path):
    return [entry_str(entry, path) for entry in catalog_entries(body, path)]


def extract_script(body, path):
    return [entry_str(entry, path) for entry in script_entries(body)]


def extract_component_script(body, path):
    return [entry_str(entry, path) for entry in component_entries(body, path)]


def is_catalog(path):
    parts = {part.lower() for part in path.replace("\\", "/").split("/")}
    return bool(parts & CATALOG_DIRS)


C1 = re.compile(
    r"することができ(る|ます|ません)|を行(う|い|います|った|って)|を実行(する|します)"
)


C2 = re.compile(
    r"ご[぀-ヿ一-鿿]{1,8}いただけますよう"
    r"|させていただ"
    r"|お[぀-ヿ一-鿿]{1,8}になられ"
    r"|ご[一-鿿]{1,8}してください"
)  # kanji only: 「ご自身で設定してください」 passes


C3 = re.compile(r"(ます|ました)$")


C4 = re.compile(r"^[一-鿿]{2,4}する$")


C5_BARE = {
    "こちら",
    "詳しくはこちら",
    "こちらから",
    "こちらをご覧ください",
    "こちらをクリック",
}
