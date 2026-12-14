"""Files in scope, suppressions, the report, and the colours the theme declares."""

import json
import os
import re

from slop_patterns import (
    CLASS_SELECTOR,
    CONST_ARRAY,
    CSS_IMPORT,
    CSS_MEMBER,
    FUNC_COLOR,
    HEX,
    HIDDEN_CLASS,
    IMPORT_STMT,
    MODERN_COLOR,
    SCOPE_SUFFIXES,
    SHORT_STRING,
    SKIP_DIRS,
    SKIP_NAMES,
    SKIP_PATTERNS,
    STYLE_BLOCK,
    TEMPLATE_STRING,
    THEME_COLOR_NAME,
)

CARD_STEM_EXCLUDED = (
    "tab",
    "tabs",
    "dropdown",
    "menu",
    "nav",
    "popover",
    "tooltip",
    "flyout",
    "drawer",
)


ROLE_DIALOG = re.compile(r"""(?<![\w:-])role\s*=\s*["']dialog["']""")


VOID_TAGS = {
    "img",
    "br",
    "hr",
    "input",
    "meta",
    "link",
    "source",
    "track",
    "wbr",
    "area",
    "base",
    "col",
    "embed",
    "param",
}


SUPPRESS = re.compile(
    r"product-ui:\s*ignore(?P<file>-file)?\s+(?P<id>[SC]\d+)(?P<rest>[^\n]*)"
)


RUN_WIDE = {"S4", "S5", "S6", "S7"}


def parse_suppressions(text):
    """Return (by_line, by_file, bare): line->ids, ids, and lines of reason-less forms."""
    by_line, by_file, bare = {}, set(), []
    for match in SUPPRESS.finditer(text):
        line = line_of(text, match.start())
        reason = re.sub(r"(\*/\}?|-->)\s*$", "", match.group("rest")).strip()
        if not reason:
            bare.append(line)
            continue
        check_id = match.group("id")
        if match.group("file"):
            by_file.add(check_id)
        else:
            by_line.setdefault(line, set()).add(check_id)
            by_line.setdefault(line + 1, set()).add(check_id)
    return by_line, by_file, bare


class Report:
    def __init__(self):
        self.findings = []
        self.by_line = {}
        self.by_file = set()
        self.run_ids = set()

    def begin_file(self, text, path):
        self.by_line, self.by_file, bare = parse_suppressions(text)
        self.run_ids |= self.by_file & RUN_WIDE
        for line in bare:
            self.findings.append(
                {
                    "severity": "WARN",
                    "id": "S0",
                    "file": path,
                    "line": line,
                    "message": "suppression carries no reason, so it suppresses nothing",
                }
            )

    def add(self, severity, check_id, path, line, message):
        """Record a finding; False when a suppression silenced it."""
        if path == "(project)":
            if check_id in self.run_ids:
                return False
        elif check_id in self.by_file or check_id in self.by_line.get(line, ()):
            return False
        self.findings.append(
            {
                "severity": severity,
                "id": check_id,
                "file": path,
                "line": line,
                "message": message,
            }
        )
        return True

    @property
    def errors(self):
        return [f for f in self.findings if f["severity"] == "ERROR"]

    @property
    def warnings(self):
        return [f for f in self.findings if f["severity"] == "WARN"]


def strip_comments(text):
    """Blank out comment bodies, keeping newlines so line numbers stay put."""

    def blank(match):
        return re.sub(r"[^\n]", " ", match.group(0))

    text = re.sub(r"/\*.*?\*/", blank, text, flags=re.DOTALL)
    text = re.sub(r"<!--.*?-->", blank, text, flags=re.DOTALL)
    text = re.sub(r"(?m)(?<![:\w])//[^\n]*", blank, text)
    return text


def line_of(text, index):
    return text.count("\n", 0, index) + 1


def safe_float(text):
    """float(text), or None for a malformed number such as "." or "1.2.3"."""
    try:
        return float(text)
    except (TypeError, ValueError):
        return None


def collect_files(roots):
    found = set()
    for root in roots:
        if os.path.isfile(root):
            found.add(root)
            continue
        for base, dirs, names in os.walk(root):
            dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
            for name in names:
                if not name.endswith(SCOPE_SUFFIXES):
                    continue
                if name in SKIP_NAMES or any(p in name for p in SKIP_PATTERNS):
                    continue
                found.add(os.path.join(base, name))
    return sorted(found)


def find_theme(roots):
    """theme.css beneath the paths, then up to four directories above them."""
    start = os.path.commonpath([os.path.abspath(r) for r in roots])
    if os.path.isfile(start):
        start = os.path.dirname(start)
    for base, dirs, names in os.walk(start):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for name in SKIP_NAMES:
            if name in names:
                return os.path.join(base, name)
    base = start
    for _ in range(4):
        base = os.path.dirname(base)
        if not base or base == os.path.dirname(base):
            break
        for name in SKIP_NAMES:
            candidate = os.path.join(base, name)
            if os.path.isfile(candidate):
                return candidate
    return None


def theme_colors(theme_path):
    """Every colour literal the theme declares. Anything else is off-token."""
    known = set()
    for text in theme_texts(theme_path):
        for pattern in (HEX, FUNC_COLOR, MODERN_COLOR):
            for match in pattern.finditer(text):
                known.add(normalize_color(match.group(0)))
    return known


def theme_texts(theme_path):
    """The text of the theme and of the local stylesheets it imports, nested; both theme readers share this set."""
    seen, queue = set(), [theme_path]
    while queue:
        path = queue.pop()
        if not path or not os.path.isfile(path) or os.path.abspath(path) in seen:
            continue
        seen.add(os.path.abspath(path))
        with open(path, encoding="utf-8", errors="replace") as handle:
            text = handle.read()
        yield text
        queue += [resolve_import(path, spec) for spec in CSS_IMPORT.findall(text)]


def theme_color_names(theme_path):
    """The <family>-<step> names the theme defines as --color-<family>-<step>."""
    names = set()
    for text in theme_texts(theme_path):
        names.update(THEME_COLOR_NAME.findall(text))
    return names


def resolve_import(from_path, spec):
    """The local stylesheet an @import names, or None: a relative path, or a package path under the nearest node_modules.

    Tailwind's own stylesheets define its default palette, so they are left out.
    """
    if spec.startswith(("http:", "https:", "//", "tailwindcss")):
        return None
    base = os.path.dirname(os.path.abspath(from_path))
    candidates = [
        os.path.normpath(os.path.join(base, spec))
    ]  # a bare name is first a sibling file
    if not spec.startswith((".", "/")):
        while True:
            candidates.append(os.path.join(base, "node_modules", spec))
            if (
                os.path.isdir(os.path.join(base, "node_modules"))
                or os.path.dirname(base) == base
            ):
                break
            base = os.path.dirname(base)
    for candidate in candidates:
        for option in (candidate, candidate + ".css", exported_file(candidate)):
            if option and os.path.isfile(option):
                return option
    return None


def exported_file(candidate):
    """The file a package's package.json "exports" names for the subpath of <node_modules>/<name>/<subpath>, or None."""
    head, _, rest = candidate.replace("\\", "/").rpartition("/node_modules/")
    if not rest:
        return None
    parts = rest.split("/")
    size = 2 if rest.startswith("@") else 1
    root = os.path.join(head, "node_modules", *parts[:size])
    try:
        with open(os.path.join(root, "package.json"), encoding="utf-8") as handle:
            exports = json.load(handle).get("exports")
    except (OSError, ValueError):
        return None
    sub = "/".join(parts[size:])
    target = (
        exports.get("./" + sub if sub else ".") if isinstance(exports, dict) else None
    )
    if isinstance(target, dict):
        target = target.get("style") or target.get("default")
    return (
        os.path.normpath(os.path.join(root, target))
        if isinstance(target, str)
        else None
    )


def normalize_color(value):
    return re.sub(r"\s+", "", value).lower()


def blank(text):
    return re.sub(r"[^\n]", " ", text)


def unused_style_spans(body, path):
    """(open, close) offsets of each rule in a markup file's <style> blocks whose class selectors match no class of the file."""
    if path.endswith(".css"):
        return []
    styles = [m.span() for m in STYLE_BLOCK.finditer(body)]
    if not styles:
        return []
    outside = body
    for a, b in styles:
        outside = outside[:a] + blank(outside[a:b]) + outside[b:]
    used = set(
        re.findall(r"[\w-]+", outside)
    )  # a bound class (:class, class:, classList) names the class outside a class attribute
    spans = []
    for before, start, end in innermost_blocks(body):
        if not any(a <= start < b for a, b in styles):
            continue
        classes = CLASS_SELECTOR.findall(body[before + 1 : start])
        if classes and not used.intersection(classes):
            spans.append((start, end))
    return spans


def balanced_end(text, open_index):
    """Index just after the parenthesis that closes text[open_index], or -1."""
    depth, quote, skip = 0, None, False
    for i in range(open_index, len(text)):
        ch = text[i]
        if skip:
            skip = False
        elif quote:
            if ch == "\\":
                skip = True
            elif ch == quote:
                quote = None
        elif ch in "\"'`":
            quote = ch
        elif ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
            if depth == 0:
                return i + 1
    return -1


BRACES = re.compile(r"[{}]")


def innermost_blocks(text):
    """(index of the brace before the open one or -1, open index, close index) of each { } pair that holds no brace."""
    out, before_open, last_char, last_pos = [], -1, None, -1
    for match in BRACES.finditer(text):
        char, pos = match.group(0), match.start()
        if char == "}" and last_char == "{":
            out.append((before_open, last_pos, pos))
        before_open, last_char, last_pos = last_pos, char, pos
    return out


def state_view(text):
    """Code with imports, string contents and CSS-module members blanked.

    Offsets and newlines stay put. An identifier that survives is code, so a class named
    "error" in a string or an imported type named error does not count as a state branch.
    """
    text = IMPORT_STMT.sub(lambda m: blank(m.group(0)), text)
    text = CSS_MEMBER.sub(lambda m: blank(m.group(0)), text)

    def template(match):
        raw, out, last = match.group(0), [], 0
        for hole in re.finditer(r"\$\{[^}]*\}", raw):
            out += [blank(raw[last : hole.start()]), hole.group(0)]
            last = hole.end()
        return "".join(out) + blank(raw[last:])

    text = TEMPLATE_STRING.sub(template, text)
    return SHORT_STRING.sub(
        lambda m: m.group(0)[0] + blank(m.group(0)[1:-1]) + m.group(0)[-1], text
    )


def has_token(attrs, name):
    return bool(re.search(r"(?<![\w-])" + name + r"(?![\w-])", attrs))


def constant_array_receiver(code, dot):
    """True when the receiver of the .map( at dot is a constant: an array literal written in place, a name in capitals, or one bound in the file with const to an array literal or to Array.from({ length })."""
    before = code[max(0, dot - 200) : dot]
    # STATUSES.filter((s) => s !== current).map: the receiver is the list the chain starts from.
    before = re.sub(
        r"(?:\s*\.(?:filter|slice|sort|toSorted|reverse|toReversed)\((?:[^()]|\((?:[^()]|\([^()]*\))*\))*\))+\s*$",
        "",
        before,
    )[-80:]
    # [1, 2, 3, 4, 5].map, on one line or many: a literal with an element, where rows[0].map indexes a value.
    head = code[:dot].rstrip()
    if head.endswith("]"):
        depth, i = 0, len(head) - 1
        while i >= 0:
            depth += head[i] == "]"
            depth -= head[i] == "["
            if depth == 0:
                break
            i -= 1
        opener = head[:i].rstrip()[-1:] if i >= 0 else ""
        if i >= 0 and head[i + 1 : -1].strip() and not re.match(r"[\w$\])]", opener):
            return True
    # A name in capitals is a constant by convention, imported ones included: STATUSES.map, Object.entries(LABELS).map.
    if re.search(
        r"(?:\bObject\.(?:entries|values|keys)\(\s*)?(?<![\w$.])[A-Z][A-Z0-9_]+\s*\)?\??$",
        before,
    ):
        return True
    found = re.search(r"([\w$]+)\??$", before)
    return bool(found) and bool(
        re.search(CONST_ARRAY.format(name=re.escape(found.group(1))), code)
    )


def skip_link(attrs, text):
    """True for a skip link (href="#..." and text starting with Skip) and for visually hidden text."""
    if HIDDEN_CLASS.search(attrs):
        return True
    return bool(
        re.search(r"""(?<![\w-])href\s*=\s*["']#""", attrs)
    ) and text.strip().lower().startswith("skip")
