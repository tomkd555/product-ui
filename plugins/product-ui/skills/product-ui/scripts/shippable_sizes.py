"""The walk ST7 takes over the elements of a page, and its findings on text under the minimum size."""

from html.parser import HTMLParser

from shippable_patterns import (
    ATTR_CLASS,
    ATTR_ID,
    CJK,
    HAS_RUN,
    HIDDEN_TAGS,
    IMPORTANT,
    JSX_ONLY,
    JSX_SIZE,
    LATIN_MAX_RUN,
    LATIN_MIN_PX,
    MIN_PX,
    STYLE_SIZE,
    SVG_SIZE,
    TW_ARBITRARY_SIZE,
    TW_SCALE,
    TW_SIZE,
    VOID_TAGS,
)
from shippable_text import collapse, resolve_size, visible_length


class SizeWalker(HTMLParser):
    """Walks markup with a stack of computed sizes and hands every run to a callback."""

    def __init__(self, cascade, on_run, vue=False):
        super().__init__(convert_charrefs=True)
        self.cascade = cascade
        self.on_run = on_run
        self.vue = vue
        self.root = {
            "tag": "",
            "id": "",
            "classes": frozenset(),
            "class_list": [],
            "hidden": False,
            "size": cascade.root_px,
            "source": "the root size",
            "owner": None,
        }
        self.stack = []

    # -- the element's own size -------------------------------------------

    def resolve(self, value):
        parent = self.stack[-2] if len(self.stack) > 1 else self.root
        return resolve_size(
            value, parent["size"], self.cascade.root_px, self.cascade.custom
        )

    def tailwind(self, frame):
        """(size, source) from the last text-* size class on the element, or None.

        Last in source order, because that is the class a stylesheet cannot reorder
        away: `text-xs text-lg` renders at the size Tailwind's own sheet puts later,
        and the author's last word is the readable guess.
        """
        for name in reversed(frame["class_list"]):
            arbitrary = TW_ARBITRARY_SIZE.fullmatch(name)
            if arbitrary:
                size = self.resolve(arbitrary.group(1) + arbitrary.group(2))
                if size is not None:
                    return size, f"the class {name}"
            step = TW_SIZE.fullmatch(name)
            if step:
                declared = self.cascade.custom.get(f"--text-{step.group(1)}")
                size = self.resolve(declared) if declared else None
                return (
                    size if size is not None else TW_SCALE[step.group(1)],
                    f"the class {name}",
                )
        return None

    def declared(self, raw, frame):
        """(size, source) from this element's own declarations, or (None, None).

        Precedence, as ban-list.md sets it: an inline !important, a stylesheet
        !important rule, the inline style, the SVG presentation attribute, a Tailwind
        class, then the matching rules.
        """
        inline = STYLE_SIZE.search(raw) or JSX_SIZE.search(raw)
        inline_size = self.resolve(inline.group(1)) if inline else None
        rule = self.cascade.best(self.stack)
        rule_size = self.resolve(rule.value) if rule else None

        if inline_size is not None and IMPORTANT.search(inline.group(1)):
            return inline_size, "inline !important"
        if rule_size is not None and rule.important:
            return rule_size, rule.selector
        if inline_size is not None:
            return inline_size, "inline"
        svg = SVG_SIZE.search(raw)
        if svg:
            size = self.resolve(svg.group(1))
            if size is not None:
                return size, "the font-size attribute"
        utility = self.tailwind(frame)
        if utility:
            return utility
        if rule_size is not None:
            return rule_size, rule.selector
        return None, None

    # -- the stack ---------------------------------------------------------

    def hides(self, tag, raw):
        """A Vue <template> renders at any depth, and so does a JSX component such as <Title>."""
        if raw[1:2].isupper() or (tag == "template" and self.vue):
            return False
        return tag in HIDDEN_TAGS

    def push(self, tag, raw):
        parent = self.stack[-1] if self.stack else self.root
        names = []
        for match in ATTR_CLASS.finditer(raw):
            names.extend((match.group(1) or match.group(2) or "").split())
        ident = ATTR_ID.search(raw)
        frame = {
            "tag": tag.lower(),
            "id": (ident.group(1) or ident.group(2) or "") if ident else "",
            "classes": frozenset(names),
            "class_list": names,
            "hidden": parent["hidden"] or self.hides(tag.lower(), raw),
        }
        self.stack.append(frame)
        size, source = self.declared(raw, frame)
        if size is None:
            frame["size"] = parent["size"]
            frame["owner"] = parent["owner"]
            frame["source"] = (
                f"inherited from {frame['owner']}"
                if frame["owner"]
                else parent["source"]
            )
        else:
            frame["size"] = size
            frame["owner"] = describe_element(frame)
            frame["source"] = source
        return frame

    def handle_starttag(self, tag, attrs):
        raw = self.get_starttag_text() or ""
        self.push(tag, raw)
        if tag.lower() in VOID_TAGS or raw.rstrip().endswith("/>"):
            self.stack.pop()

    def handle_startendtag(self, tag, attrs):
        self.push(tag, self.get_starttag_text() or "")
        self.stack.pop()

    def handle_endtag(self, tag):
        tag = tag.lower()
        for index in range(len(self.stack) - 1, -1, -1):
            if self.stack[index]["tag"] == tag:
                del self.stack[index:]
                return

    def handle_data(self, data):
        frame = self.stack[-1] if self.stack else self.root
        text = data.strip()
        if (
            frame["hidden"]
            or not text
            or JSX_ONLY.match(text)
            or not HAS_RUN.search(text)
        ):
            return
        self.on_run(collapse(text), frame, self.getpos()[0])


def describe_element(frame):
    name = frame["tag"] or "html"
    if frame["classes"]:
        name += "." + sorted(frame["classes"])[0]
    elif frame["id"]:
        name += "#" + frame["id"]
    return f"<{name}>"


def report_small_run(rep, path, line, text, size, source):
    """The one ST7 rule, shared by the markup walker and --dom."""
    if size >= MIN_PX:
        return
    length = visible_length(text)
    if not CJK.search(text) and length <= LATIN_MAX_RUN and size >= LATIN_MIN_PX:
        return
    rep.add(
        "ERROR",
        "ST7",
        path,
        line,
        text,
        f"{length} characters at {size:g}px, from {source}; "
        f"the minimum is {MIN_PX:g}px, and {LATIN_MIN_PX:g}px only for a Latin-only "
        f"run of at most {LATIN_MAX_RUN} characters",
    )
