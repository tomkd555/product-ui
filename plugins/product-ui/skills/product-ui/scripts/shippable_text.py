"""The strings of a file, the report, and the rules shared by the checks."""

import json
import re
from pathlib import Path

from shippable_patterns import (
    ABSOLUTE_UNITS,
    CATALOG_DIRS,
    CATALOG_SUFFIXES,
    CSS_KEYWORDS,
    CSS_RELATIVE,
    HEADING_OPEN,
    IMPORTANT,
    LANDING_DIRS,
    LANDING_NAMES,
    LENGTH,
    MATH_CALL,
    PX_LITERAL,
    SCOPE_SUFFIXES,
    SCRIPT_SKIP,
    SCRIPT_SUFFIXES,
    SKIP_DIRS,
    SKIP_PATTERNS,
    ST9_EN_METHOD,
    ST9_JA_METHOD,
    ST9_JA_NEGATION,
    ST10_ROOT_PX,
    VAR_CALL,
)

ST9_EN_NEGATION = re.compile(
    r"\b(?:not|never|without|un(?:tested|adjusted|tuned|fitted))\b|n't\b|"
    r"\bno\s+(?:significance|tests?|adjustments?|corrections?|hypothesis)\b",
    re.IGNORECASE,
)


# Test talk explains a statistic; a column heading only names it.
ST9_TEST_TALK = re.compile(
    r"p値|偽陽性|信頼区間|記述統計|有意水準|帰無|対立仮説|検定統計量|[tTχ]検定|カイ二乗検定|"
    r"\b(?:hypothesis|p-values?|false positives?|confidence intervals?|null hypothesis|descriptive statistics?)\b",
    re.IGNORECASE,
)


ST9_TEST_TALK_MIN = 10


# A cookie, consent or privacy notice carries 統計 and a negation as legal text.
NOTICE_ATTR = re.compile(
    r"\b(?:class(?:Name)?|id)\s*=\s*[\"']([^\"']*(?:cookie|consent|privacy|gdpr)[^\"']*)[\"']",
    re.IGNORECASE,
)


NOTICE_KEY = re.compile(r"cookie|consent|privacy|gdpr", re.IGNORECASE)


OPEN_TAG = re.compile(r"<(?P<tag>[A-Za-z][\w.-]*)\b[^<>]*>")


PROP_TEXT = re.compile(
    r"\b(?P<name>label|placeholder|description|helperText|helpText|hint|title|aria-label|"
    r"alt|caption|subtitle|legend|tooltip)\s*=\s*\{?\s*[\"'](?P<text>[^\"'{}]+)[\"']",
    re.IGNORECASE,
)


TEXT_NODE = re.compile(r">(?P<text>[^<>{}]+)<")


HAS_WORD = re.compile(r"[぀-ヿ一-鿿A-Za-z]")


FIX = {
    "ST1": "delete it; a screen is for using",
    "ST2": "delete the positional phrase; copy never describes the layout",
    "ST3": "delete it, or replace it with the data or the action it stands in front of",
    "ST4": "delete it, or replace it with the format, the limit or the consequence",
    "ST5": "delete it, or make the encoding unambiguous",
    "ST6": "move the sequence into a dismissible first-run surface, or drop it",
    "ST7": "raise the size to 14px (12px for a Latin-only run of at most 24 characters), "
    "or delete the run",
    "ST8": "replace it with real content, or leave the slot empty and ask the user",
    "ST9": "move the definition into a tooltip or a help page; a kept data-fact note is restated in the positive",
    "ST10": "raise the declared size to 14px (12px only where every element the rule "
    "reaches is a Latin-only run of at most 24 characters), or delete the rule",
}


class Report:
    def __init__(self, checks=None):
        self.findings = []
        self.checks = set(checks) if checks else None

    def add(self, severity, check_id, path, line, text, message):
        if self.checks is not None and check_id not in self.checks:
            return
        self.findings.append(
            {
                "severity": severity,
                "id": check_id,
                "file": str(path),
                "line": line,
                "text": collapse(text)[:120],
                "message": message,
                "fix": FIX[check_id],
            }
        )

    @property
    def errors(self):
        return [f for f in self.findings if f["severity"] == "ERROR"]

    @property
    def warnings(self):
        return [f for f in self.findings if f["severity"] == "WARN"]


class Seg:
    """One string a user will see, with where it came from."""

    def __init__(self, text, line, start, source, heading=False, notice=False):
        self.text = text.strip()
        self.line = line
        self.start = start
        self.source = source  # "text" or a prop name, lowercased
        self.heading = heading  # the text of an h1-h3 or a heading component
        self.notice = notice  # inside a cookie, consent or privacy container


def collapse(text):
    return re.sub(r"\s+", " ", text).strip()


def visible_length(text):
    return len(re.sub(r"\s+", "", text))


def blank(match):
    """Keep the newlines so line numbers stay put."""
    return re.sub(r"[^\n]", " ", match.group(0))


def strip_hidden(text):
    text = re.sub(
        r"<script\b.*?</script>", blank, text, flags=re.DOTALL | re.IGNORECASE
    )
    text = re.sub(r"<style\b.*?</style>", blank, text, flags=re.DOTALL | re.IGNORECASE)
    text = re.sub(
        r"<(code|pre)\b.*?</\1>", blank, text, flags=re.DOTALL | re.IGNORECASE
    )
    # Lower case only: a JSX <Title> component is visible text.
    text = re.sub(
        r"<(noscript|title)(?=[\s>]).*?</\1\s*>", blank, text, flags=re.DOTALL
    )
    text = re.sub(r"/\*.*?\*/", blank, text, flags=re.DOTALL)
    text = re.sub(r"<!--.*?-->", blank, text, flags=re.DOTALL)
    # Not a comment after a scheme, a word, or inside a quoted attribute value:
    # href="//cdn.example.com" must survive.
    text = re.sub(r"(?m)(?<![:\w\"'=])//[^\n]*", blank, text)
    return text


def line_of(body, index):
    return body.count("\n", 0, index) + 1


def is_catalog_path(path):
    """A .json or .ts file under a message-catalog directory."""
    return Path(path).suffix.lower() in CATALOG_SUFFIXES and bool(
        {part.lower() for part in Path(path).parts} & CATALOG_DIRS
    )


def in_script_scope(path):
    suffix = path.suffix.lower()
    if is_catalog_path(path):
        return True
    return suffix in SCRIPT_SUFFIXES and not SCRIPT_SKIP.search(path.name)


def collect_files(root):
    root = Path(root)
    if root.is_file():
        return [root]
    found = []
    for path in sorted(root.rglob("*")):
        if not path.is_file() or not (
            path.suffix.lower() in SCOPE_SUFFIXES or in_script_scope(path)
        ):
            continue
        if any(part in SKIP_DIRS for part in path.parts):
            continue
        if any(p in path.name for p in SKIP_PATTERNS):
            continue
        found.append(path)
    return found


def find_tokens(root):
    """The nearest tokens.json at or above the scanned path, as check_copy.py finds it."""
    base = Path(root).resolve()
    if not base.is_dir():
        base = base.parent
    for _ in range(4):
        candidate = base / "tokens.json"
        if candidate.is_file():
            return candidate
        if base.parent == base:
            break
        base = base.parent
    return None


def surface_of(root):
    """meta.surface from the nearest tokens.json, or None."""
    path = find_tokens(root)
    if not path:
        return None
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    surface = (doc.get("meta") or {}).get("surface")
    return surface.lower() if isinstance(surface, str) else None


def is_landing(path):
    parts = {part.lower() for part in Path(path).parts}
    if parts & LANDING_DIRS:
        return True
    name = Path(path).name.lower()
    return any(hint in name for hint in LANDING_NAMES)


def element_spans(body, opens):
    """(start, end) of each element whose open-tag match is in opens, to its matching close tag."""
    spans = []
    for match in opens:
        tag = re.match(r"<([A-Za-z][\w.-]*)", match.group(0)).group(1)
        if match.group(0).endswith("/>"):
            continue
        depth, end = 1, len(body)
        for other in re.compile(r"<(/?)" + re.escape(tag) + r"\b[^<>]*>").finditer(
            body, match.end()
        ):
            depth += (
                -1 if other.group(1) else (0 if other.group(0).endswith("/>") else 1)
            )
            if depth == 0:
                end = other.start()
                break
        spans.append((match.end() - 1, end))
    return spans


def in_span(spans, index):
    return any(start <= index < end for start, end in spans)


def segments(body):
    headings = element_spans(body, HEADING_OPEN.finditer(body))
    notices = element_spans(
        body, [m for m in OPEN_TAG.finditer(body) if NOTICE_ATTR.search(m.group(0))]
    )
    found = []
    for match in TEXT_NODE.finditer(body):
        text = match.group("text")
        if not HAS_WORD.search(text) or len(text.strip()) < 2:
            continue
        found.append(
            Seg(
                text,
                line_of(body, match.start()),
                match.start(),
                "text",
                in_span(headings, match.start()),
                in_span(notices, match.start()),
            )
        )
    for match in PROP_TEXT.finditer(body):
        text = match.group("text")
        if not HAS_WORD.search(text):
            continue
        found.append(
            Seg(
                text,
                line_of(body, match.start()),
                match.start(),
                match.group("name").lower(),
                notice=in_span(notices, match.start()),
            )
        )
    return found


def bigrams(text):
    packed = re.sub(r"\s+", "", text)
    if not HAS_WORD.search(packed):
        return set()
    return {packed[i : i + 2] for i in range(len(packed) - 1)} or {packed}


def overlap(label, helper):
    """How much of the label survives inside the helper text."""
    left, right = bigrams(label), bigrams(helper)
    if not left:
        return 0.0
    return len(left & right) / len(left)


def defends_method(text, notice=False):
    """ST9 - a method word next to a negation (not in a notice), or test talk long enough to be a sentence."""
    negated = not notice and (
        (ST9_JA_METHOD.search(text) and ST9_JA_NEGATION.search(text))
        or (ST9_EN_METHOD.search(text) and ST9_EN_NEGATION.search(text))
    )
    return bool(negated) or (
        visible_length(text) > ST9_TEST_TALK_MIN and bool(ST9_TEST_TALK.search(text))
    )


def resolve_size(value, parent, root, custom, depth=0):
    """A font-size value in px, or None where a browser is needed to settle it."""
    if value is None or depth > 4:
        return None
    value = IMPORTANT.sub("", value).strip().lower()
    if not value:
        return None
    if value == "inherit":
        # `inherit` takes the parent's size, as the keyword means.
        return parent
    if value in CSS_KEYWORDS:
        return CSS_KEYWORDS[value]
    if value in CSS_RELATIVE:
        return parent * CSS_RELATIVE[value]
    match = VAR_CALL.search(value)
    if match:
        name, fallback = match.group(1), match.group(2)
        if name in custom:
            return resolve_size(custom[name], parent, root, custom, depth + 1)
        # A var() fallback is used when the property is undefined, as a browser does.
        return (
            resolve_size(fallback, parent, root, custom, depth + 1)
            if fallback
            else None
        )
    if MATH_CALL.search(value):
        literals = [float(found) for found in PX_LITERAL.findall(value)]
        return min(literals) if literals else None
    match = LENGTH.match(value)
    if not match:
        return None
    number, unit = float(match.group(1)), (match.group(2) or "px").lower()
    if unit in ABSOLUTE_UNITS:
        return number * ABSOLUTE_UNITS[unit]
    if unit == "rem":
        return number * root
    if unit == "em":
        return number * parent
    return number * parent / 100.0  # %


def literal_size(value):
    """What ST10 judges: px, rem against 16px, pt, and the keywords. Else None."""
    value = IMPORTANT.sub("", value).strip().lower()
    if value in CSS_KEYWORDS:
        return CSS_KEYWORDS[value]
    match = LENGTH.match(value)
    if not match:
        return None
    number, unit = float(match.group(1)), (match.group(2) or "px").lower()
    if unit in ABSOLUTE_UNITS:
        return number * ABSOLUTE_UNITS[unit]
    return number * ST10_ROOT_PX if unit == "rem" else None


def px_of(value):
    """A plain px measurement, as a cdp.js dump writes it."""
    match = LENGTH.match(str(value or "").strip().lower())
    if not match or (match.group(2) or "px").lower() != "px":
        return None
    return float(match.group(1))


class Rule:
    """One selector's font-size, with what the cascade sorts it by."""

    __slots__ = ("selector", "chain", "value", "important", "specificity", "order")

    def __init__(self, selector, chain, value, important, order):
        self.selector = selector
        self.chain = chain
        self.value = value
        self.important = important
        self.specificity = (
            sum(len(ids) for _, ids, _ in chain),
            sum(len(cls) for _, _, cls in chain),
            sum(1 for tag, _, _ in chain if tag),
        )
        self.order = order

    @property
    def rank(self):
        return (self.important, self.specificity, self.order)
