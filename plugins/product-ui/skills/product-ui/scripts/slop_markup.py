"""Reading tags and markup, and the checks of gradient text, glass, entrances and states."""

import re

from slop_files import (
    CARD_STEM_EXCLUDED,
    ROLE_DIALOG,
    VOID_TAGS,
    constant_array_receiver,
    has_token,
    line_of,
    safe_float,
    state_view,
)
from slop_patterns import (
    AOS_ATTR,
    BACKDROP_CLASS,
    BACKDROP_DECL,
    BG_CLIP_TEXT,
    CARD_TOKEN,
    CARD_UTILITY,
    CLASS_ATTR,
    EMPTY_BRANCH,
    ENTRANCE_CLASS,
    ENTRY_INPUT,
    ENTRY_TEXTAREA,
    ERROR_BRANCH,
    FETCH_CALL,
    FIELD_TAG,
    FORM_END,
    FORM_SEARCH_ROLE,
    FORM_SEARCH_WORDS,
    FORM_TAG,
    FORM_VALUE_ATTR,
    INITIAL_HIDDEN,
    LETTER_SPACING_DECL,
    LOADING_BRANCH,
    MAP_RENDERS,
    SEARCH_FIELD,
    STATIC_ANIMATIONS,
    STRING_LITERAL,
    TAG_OPEN,
    TRACKING_ARBITRARY,
)


def open_tags(body):
    """Yield (offset, tag name, attribute text) for each opening tag and each @apply line."""
    for tag in TAG_OPEN.finditer(body):
        parsed = None if tag.group(1) else read_tag(body, tag.end())
        if parsed:
            yield tag.start(), tag.group(2), parsed[1]
    for apply in re.finditer(r"@apply\b[^;}]*", body):
        yield apply.start(), "@apply", apply.group(0)


def next_sibling_tag(body, offset, name):
    """Lower-cased name of the opening tag that follows the element opened at offset, or None."""
    parsed = read_tag(body, offset + 1 + len(name))
    if not parsed or parsed[2] or name in VOID_TAGS:
        return None
    depth, pos = 1, parsed[0]
    while depth:
        tag = TAG_OPEN.search(body, pos)
        if not tag:
            return None
        end = body.find(">", tag.end())
        pos = len(body) if end < 0 else end + 1
        if tag.group(2) != name:
            continue
        if tag.group(1):
            depth -= 1
        else:
            opened = read_tag(body, tag.end())
            if opened:
                pos = opened[0]
                depth += 0 if opened[2] else 1
    following = TAG_OPEN.search(body, pos)
    if not following or following.group(1):
        return None
    return following.group(2).lower()


def tracking_em(text, size):
    """Letter-spacing in em that Tailwind tracking classes or style declarations set, the largest of them, or 0."""
    values = [
        0.05 if m.group(0).endswith("wider") else 0.1
        for m in re.finditer(r"(?<![\w-])tracking-(?:wider|widest)(?![\w-])", text)
    ]
    for pattern in (TRACKING_ARBITRARY, LETTER_SPACING_DECL):
        for m in pattern.finditer(text):
            number = safe_float(m.group(1))
            if number is not None:
                values.append(
                    number / (size or 16) if m.group(2).lower() == "px" else number
                )
    return max(values, default=0)


def check_gradient_text_and_glass(tags, rep, rel, body):
    """S12 and S13 on one file."""
    # S12 - gradient text.
    for offset, _, attrs in tags:
        if has_token(attrs, "bg-clip-text") and has_token(attrs, "text-transparent"):
            rep.add(
                "WARN",
                "S12",
                rel,
                line_of(body, offset),
                "gradient text (bg-clip-text with text-transparent); set the text in a plain colour",
            )
    # The -webkit- form and the standard one usually sit together: one finding per line.
    for line in sorted(
        {line_of(body, match.start()) for match in BG_CLIP_TEXT.finditer(body)}
    ):
        rep.add(
            "WARN",
            "S12",
            rel,
            line,
            "background-clip: text paints gradient text; set the text in a plain colour",
        )

    # S13 - glass, except a full-viewport overlay.
    for offset, name, attrs in tags:
        overlay = name.endswith("Overlay") or (
            has_token(attrs, "fixed") and has_token(attrs, "inset-0")
        )
        if BACKDROP_CLASS.search(attrs) and not overlay:
            rep.add(
                "WARN",
                "S13",
                rel,
                line_of(body, offset),
                "backdrop blur on content; a blurred translucent panel is glass, so use a solid surface",
            )
    glass_lines = set()
    for match in BACKDROP_DECL.finditer(body):
        start = body.rfind("{", 0, match.start()) + 1
        end = body.find("}", match.end())
        block = body[start : len(body) if end < 0 else end]
        selector = body[body.rfind("}", 0, max(start - 1, 0)) + 1 : max(start - 1, 0)]
        covers_viewport = re.search(r"position\s*:\s*fixed", block) and re.search(
            r"inset\s*:\s*0\b", block
        )
        line = line_of(body, match.start())
        if "overlay" in selector.lower() or covers_viewport or line in glass_lines:
            continue
        glass_lines.add(line)
        rep.add(
            "WARN",
            "S13",
            rel,
            line,
            "backdrop-filter blur on content; a blurred translucent panel is glass, so use a solid surface",
        )


def check_entrances(tags, rep, rel, body):
    """S14 on one file."""
    # S14 - one entrance animation repeated.
    entrances = {}
    for offset, _, attrs in tags:
        keys = {
            "animate-" + m.group(1)
            for m in ENTRANCE_CLASS.finditer(attrs)
            if not m.group(1).lstrip("[").startswith(STATIC_ANIMATIONS)
            and not ("infinite" in m.group(1) and m.group(1).startswith("["))
        }
        keys |= {"data-aos " + m.group(1) for m in AOS_ATTR.finditer(attrs)}
        if "whileInView" in attrs:
            keys.add("whileInView")
        if INITIAL_HIDDEN.search(attrs):
            keys.add("initial opacity 0")
        for key in keys:
            entrances.setdefault(key, []).append(offset)
    for key, offsets in entrances.items():
        if len(offsets) >= 3:
            rep.add(
                "WARN",
                "S14",
                rel,
                line_of(body, offsets[0]),
                f"the same entrance animation ({key}) on {len(offsets)} elements; animate what changes state",
            )


def check_states(path, body, rep, rel):
    """S16 on one file."""
    # S16 - empty, loading and error states.
    if path.endswith((".html", ".jsx", ".tsx", ".vue", ".svelte", ".astro")):
        code = state_view(body)
        listing = next(
            (
                m
                for m in MAP_RENDERS.finditer(code)
                if not constant_array_receiver(code, m.start())
            ),
            None,
        )
        if listing and not EMPTY_BRANCH.search(code):
            rep.add(
                "WARN",
                "S16",
                rel,
                line_of(code, listing.start()),
                "the file renders a collection and has no empty state",
            )
        fetching = FETCH_CALL.search(code)
        if fetching:
            for pattern, state in (
                (LOADING_BRANCH, "loading"),
                (ERROR_BRANCH, "error"),
            ):
                if not pattern.search(code):
                    rep.add(
                        "WARN",
                        "S16",
                        rel,
                        line_of(code, fetching.start()),
                        f"the file fetches data and has no {state} state",
                    )


def read_tag(text, start):
    """From just after a tag name: (end, attrs, self_closing), or None when the tag never closes."""
    depth, quote = 0, None
    for i in range(start, len(text)):
        ch = text[i]
        if quote:
            if ch == quote:
                quote = None
        elif ch in "\"'`":
            quote = ch
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth = max(0, depth - 1)
        elif ch == ">" and depth == 0:
            return i + 1, text[start:i], text[i - 1] == "/"
    return None


def class_tokens(attrs):
    """Tokens of a class/className attribute; a {...} expression yields its string literals only."""
    found = CLASS_ATTR.search(attrs)
    if not found:
        return []
    rest = attrs[found.end() :]
    if rest[:1] in ('"', "'"):
        close = rest.find(rest[0], 1)
        return rest[1 : close if close > 0 else len(rest)].split()
    if rest[:1] == "{":
        depth, end = 0, len(rest)
        for i, ch in enumerate(rest):
            depth += (ch == "{") - (ch == "}")
            if depth == 0:
                end = i
                break
        return [
            token
            for m in STRING_LITERAL.finditer(rest[:end])
            for token in next(g for g in m.groups() if g is not None).split()
        ]
    return rest.split()[:1]


def search_form_attrs(attrs):
    """True when the form tag has role=search, or an action, id or class value that holds a search word as a whole token."""
    if FORM_SEARCH_ROLE.search(attrs):
        return True
    for m in FORM_VALUE_ATTR.finditer(attrs):
        value = re.sub(
            r"(?<=[a-z0-9])(?=[A-Z])", " ", next(g for g in m.groups() if g is not None)
        )
        if FORM_SEARCH_WORDS & set(re.split(r"[\s_/-]+", value.lower())):
            return True
    return False


def entry_form(body):
    """Offset of the first <form> that holds an entry field and is no search, filter or lookup, else None.

    An entry field is an email, password, tel, url or file input, or a textarea. A form that holds
    one visible field, an email input, is a subscription and passes.
    """
    for form in FORM_TAG.finditer(body):
        parsed = read_tag(body, form.end())
        if not parsed:
            continue
        end = FORM_END.search(body, parsed[0])
        inner = body[parsed[0] : end.start() if end else len(body)]
        if search_form_attrs(parsed[1]) or SEARCH_FIELD.search(inner):
            continue
        if not (ENTRY_INPUT.search(inner) or ENTRY_TEXTAREA.search(inner)):
            continue
        fields = [
            f
            for f in FIELD_TAG.findall(inner)
            if not re.search(
                r"""type\s*=\s*["']?(?:hidden|submit|button|image|reset)""",
                f,
                re.IGNORECASE,
            )
        ]
        if len(fields) == 1 and re.search(
            r"""type\s*=\s*["']?email""", fields[0], re.IGNORECASE
        ):
            continue
        return form.start()
    return None


def card_kind(name, attrs):
    """None for an element that is no card, "Card" for <Card>, "card" for an exact card token, else "suffix"."""
    if name == "Card":
        return "Card"
    kind = None
    for token in class_tokens(attrs):
        found = CARD_TOKEN.search(token)
        if not found or "--" in token or CARD_UTILITY.match(token):
            continue
        if token[: found.start()].lower().endswith(CARD_STEM_EXCLUDED):
            continue
        if token == "card":
            return "card"
        kind = "suffix"
    return kind


def is_hidden(attrs):
    """True for a tag that carries role="tabpanel", hidden or aria-hidden="true"."""
    if re.search(r"""(?<![\w:-])role\s*=\s*["']tabpanel["']""", attrs):
        return True
    aria = re.search(
        r"""(?<![\w:-])aria-hidden(?:\s*=\s*("[^"]*"|'[^']*'|\{[^{}]*\}))?""", attrs
    )
    if aria and (aria.group(1) is None or "true" in aria.group(1)):
        return True
    bare = re.sub(r"\"[^\"]*\"|'[^']*'", '""', attrs)
    return bool(re.search(r"(?<![\w:@.-])hidden(?![\w-])(?!\s*=\s*\{)", bare))


def nested_cards(markup, path):
    """Yield (offset, tag name, is_error) of each card element that opens while another card is open.

    A dialog is its own surface: the search for an enclosing card stops at one, and a
    card that is itself a dialog is never nested. A tab panel, a hidden element and what it
    holds are no cards. The pair is an error when both are <Card>, or both hold the exact token card.
    """
    stack, pos = [], 0  # entries: (tag name, card kind, is_dialog, is_hidden)
    generics = path.endswith(
        (".tsx", ".jsx")
    )  # useState<Card>( holds a type argument, not a tag
    while True:
        tag = TAG_OPEN.search(markup, pos)
        if not tag:
            return
        closing, name = tag.group(1), tag.group(2)
        if closing:
            end = markup.find(">", tag.end())
            pos = len(markup) if end < 0 else end + 1
            for i in range(len(stack) - 1, -1, -1):
                if stack[i][0] == name:
                    del stack[i:]
                    break
            continue
        before = markup[tag.start() - 1] if tag.start() else " "
        if generics and (before.isalnum() or before in "_)]"):
            pos = tag.end()
            continue
        parsed = read_tag(markup, tag.end())
        if not parsed:
            return
        pos, attrs, self_closing = parsed
        is_dialog = name == "dialog" or bool(ROLE_DIALOG.search(attrs))
        hidden = is_hidden(attrs) or bool(stack and stack[-1][3])
        kind = None if hidden else card_kind(name, attrs)
        if kind and not is_dialog:
            for _, enclosing_kind, enclosing_dialog, _ in reversed(stack):
                if enclosing_dialog:
                    break
                if enclosing_kind:
                    yield tag.start(), name, kind == enclosing_kind and kind != "suffix"
                    break
        if not self_closing and name not in VOID_TAGS:
            stack.append((name, kind, is_dialog, hidden))


def in_element_text(text, index, style_spans):
    """True when index sits in the text between a tag's closing > and the next <, outside <style> blocks (`#1284` is no colour there)."""
    if any(a <= index < b for a, b in style_spans):
        return False
    gt, lt = text.rfind(">", 0, index), text.rfind("<", 0, index)
    return (
        gt > lt
        and text[gt - 1] != "="
        and not re.search(r"[;=()<>]", text[gt + 1 : index])
    )


def is_fragment_reference(text, index):
    """True for href="#id" and the like, where # opens a fragment reference."""
    window = text[max(0, index - 300) : index]
    return bool(
        re.search(
            r"(?:(?:href|src|id|xlink:href|action)\s*=\s*[\"']?[^\"'\s>]*|url\(\s*[\"']?[^)\"'\s]*)$",
            window,
            re.IGNORECASE,
        )
    )
