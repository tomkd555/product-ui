"""Reading the brief's desktop sections and the project's sources, and DK1."""

import json
import os
import re

import markup_scan

SKIP_DIRS = {"node_modules", "dist", "build", "out", ".git", "coverage"}


CODE_EXT = {".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".mts", ".cts"}


RENDERER_EXT = CODE_EXT | {".html", ".htm", ".vue", ".svelte", ".astro", ".css"}


MARKUP_EXT = {".html", ".htm", ".vue", ".svelte", ".astro"}


TITLE_ROW_HEIGHT = 48  # references/desktop.md, The window


EMPTY_CELL = {"", "-", "—", "–"}


WEB_PREFERENCE = re.compile(
    r"\b(?P<name>contextIsolation|sandbox|webSecurity|nodeIntegration)\s*:\s*(?P<value>true|false)\b"
)


UNSAFE = {
    "contextIsolation": "false",
    "sandbox": "false",
    "webSecurity": "false",
    "nodeIntegration": "true",
}


IGNORE = re.compile(
    r"product-ui:\s*ignore(?P<file>-file)?\s+(?P<id>DK\d+)(?P<reason>[^\n*]*?)\s*(?:-->|\*/|\}|$)",
    re.MULTILINE,
)


HTML_COMMENT = re.compile(r"<!--.*?-->|\{/\*.*?\*/\}|/\*.*?\*/", re.S)


CSS_COMMENT = re.compile(r"/\*.*?\*/", re.S)


DRAG = re.compile(r"""app-?region['"]?\s*:\s*['"]?drag\b""", re.I)


NO_DRAG = re.compile(r"no-drag", re.I)


CONTROL_TAGS = {
    "button",
    "a",
    "input",
    "select",
    "textarea",
    "Button",
    "IconButton",
    "Link",
}


ROLE_BUTTON = re.compile(r"""\brole\s*=\s*["']button["']""")


TITLE_ROW = re.compile(
    r"""data-region\s*=\s*(?:"title-row"|'title-row'|\{\s*["']title-row["']\s*\})"""
)


CONFIRM_CLOSE = re.compile(r"""data-confirm["']?\s*(?:=|:)\s*(?:\{\s*)?["']close["']""")


GLOBAL_SHORTCUT = re.compile(r"\bglobalShortcut\s*\.\s*register(?:All)?\s*\(")


APPLICATION_MENU = re.compile(r"\bMenu\s*\.\s*setApplicationMenu\s*\(")


WATCH_SHORTCUTS = re.compile(r"\boptimizer\s*\.\s*watchWindowShortcuts\s*\(")


CLOSE_HANDLER = re.compile(r"""\.\s*(?:on|once)\s*\(\s*["']close["']\s*,""")


KEY_SPLIT = re.compile(r"\s*,\s+|\s+/\s+|\s+or\s+")


OBJECT_FIELD = re.compile(
    r"""\b(?P<name>\w+)\s*:\s*(?:"(?P<d>[^"]*)"|'(?P<s>[^']*)')"""
)


def blank_comments(text, ext):
    """text with every comment replaced by spaces (newlines kept), so offsets and lines stay those of the file."""

    def blank(m):
        return re.sub(r"[^\n]", " ", m.group(0))

    if ext == ".css":
        return CSS_COMMENT.sub(blank, text)
    if ext in MARKUP_EXT:
        return HTML_COMMENT.sub(blank, text)
    out, i, n, quote = [], 0, len(text), None
    while i < n:
        c = text[i]
        if quote:
            out.append(c)
            if c == "\\" and i + 1 < n:
                out.append(text[i + 1])
                i += 2
                continue
            if c == quote or (c == "\n" and quote != "`"):
                quote = None
        elif c in "\"'`":
            quote = c
            out.append(c)
        elif text.startswith("//", i):
            j = text.find("\n", i)
            j = n if j < 0 else j
            out.append(" " * (j - i))
            i = j
            continue
        elif text.startswith("/*", i):
            j = text.find("*/", i + 2)
            j = n if j < 0 else j + 2
            out.append(re.sub(r"[^\n]", " ", text[i:j]))
            i = j
            continue
        else:
            out.append(c)
        i += 1
    return "".join(out)


def block_at(code, open_index):
    """(start, end) of the braces that open at open_index, strings skipped; end is just past the closing brace."""
    depth, quote, i = 0, None, open_index
    while i < len(code):
        c = code[i]
        if quote:
            if c == "\\":
                i += 1
            elif c == quote:
                quote = None
        elif c in "\"'`":
            quote = c
        elif c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                return open_index, i + 1
        i += 1
    return open_index, len(code)


def object_after(code, match):
    """(start, end) of the `{...}` literal that follows a match such as `webPreferences:`, or None when it is not a literal."""
    m = re.compile(r"\s*\{").match(code, match.end())
    if not m:
        return None
    start, end = block_at(code, m.end() - 1)
    return start, end


def find_tokens(start):
    """The nearest tokens.json at or above start (up to four directories), or None."""
    d = os.path.abspath(start)
    for _ in range(4):
        if os.path.isfile(os.path.join(d, "tokens.json")):
            return os.path.join(d, "tokens.json")
        parent = os.path.dirname(d)
        if parent == d:
            break
        d = parent
    return None


def surface_of(tokens):
    try:
        with open(tokens, encoding="utf-8") as handle:
            return str(
                (json.load(handle).get("meta") or {}).get("surface") or ""
            ).lower()
    except (OSError, ValueError, AttributeError):
        return ""


def read_lines(brief):
    if not brief:
        return []
    with open(brief, encoding="utf-8", errors="replace") as handle:
        return handle.read().split("\n")


def section(lines, heading):
    """[(line number, cells)] of the table rows under `## heading`."""
    rows, inside = [], False
    for number, line in enumerate(lines, 1):
        if line.startswith("## "):
            inside = line.strip().lower() == "## " + heading
        elif inside and line.strip().startswith("|"):
            rows.append(
                (number, [c.strip() for c in line.strip().strip("|").split("|")])
            )
    return rows


def read_window(lines):
    """({"minimum": (w, h) or None, "title_row": px}, whether the brief holds the section)."""
    window = {"minimum": None, "title_row": TITLE_ROW_HEIGHT}
    rows = section(lines, "window")
    for _, cells in rows:
        if len(cells) < 2:
            continue
        item = " ".join(cells[0].lower().split())
        if item == "minimum":
            m = re.fullmatch(r"(\d+)\s*[x×]\s*(\d+)", cells[1])
            window["minimum"] = (int(m.group(1)), int(m.group(2))) if m else None
        elif item == "title row height":
            m = re.fullmatch(r"(\d+)\s*(?:px)?", cells[1])
            if m:
                window["title_row"] = int(m.group(1))
    return window


def read_command_set(lines):
    """[{"line", "id", "place", "tab", "group", "label", "keys"}] of the brief's `## Command set`; None without the section."""
    rows = section(lines, "command set")
    header = next((cells for _, cells in rows if cells and cells[0] == "Id"), None)
    if header is None:
        return None
    column = {
        name: header.index(name)
        for name in ("Id", "Place", "Tab", "Group", "Command", "Keys")
        if name in header
    }
    out = []
    for number, cells in rows:
        if (
            cells == header
            or set("".join(cells)) <= set("-: ")
            or len(cells) < len(header)
        ):
            continue
        out.append(
            {
                "line": number,
                "id": cells[column["Id"]],
                "place": cells[column.get("Place", 0)],
                "tab": cells[column["Tab"]] if "Tab" in column else "",
                "group": cells[column["Group"]] if "Group" in column else "",
                "label": cells[column["Command"]] if "Command" in column else "",
                "keys": cells[column["Keys"]] if "Keys" in column else "",
            }
        )
    return out


def read_table_file(path):
    """[{"line", "id", "place", "tab", "group", "label", "keys"}] of the objects in a command-set.ts."""
    with open(path, encoding="utf-8", errors="replace") as handle:
        text = handle.read()
    code = blank_comments(text, ".ts")
    out = []
    for m in re.finditer(r"\{[^{}]*\bid\s*:[^{}]*\}", code):
        fields = {
            f.group("name"): f.group("d") if f.group("d") is not None else f.group("s")
            for f in OBJECT_FIELD.finditer(m.group(0))
        }
        if "id" in fields:
            out.append(
                {
                    "line": markup_scan.line_of(code, m.start()),
                    "id": fields["id"],
                    "place": fields.get("place", ""),
                    "tab": fields.get("tab", ""),
                    "group": fields.get("group", ""),
                    "label": fields.get("label", ""),
                    "keys": fields.get("keys", ""),
                }
            )
    return out


def source_files(root, subdir, extensions):
    base = os.path.join(root, *subdir.split("/"))
    out = []
    for folder, dirs, names in os.walk(base):
        dirs[:] = sorted(
            d for d in dirs if d not in SKIP_DIRS and not d.startswith(".")
        )
        for name in sorted(names):
            if os.path.splitext(name)[
                1
            ].lower() in extensions and not markup_scan.EXCLUDE_FILE.search(name):
                out.append(os.path.join(folder, name))
    return out


def normal_cell(value):
    return "" if value in EMPTY_CELL else value


def normal_keys(value):
    return "none" if value in ("", "none") else value


def key_parts(key):
    """(frozenset of lower-case modifiers, lower-case key) of `Ctrl+Shift+F10`; `Ctrl++` keeps `+` as the key."""
    parts = [p.lower() for p in re.split(r"\+(?=.)", key.strip())]
    return frozenset(parts[:-1]), parts[-1]


class Scan:
    """The files of one project and the suppressions they carry."""

    def __init__(self, rep):
        self.rep = rep
        self.lines_ok = {}  # path -> {id: lines}
        self.file_ok = {}  # path -> ids
        self.code = {}  # path -> comment-free text

    def load(self, path):
        with open(path, encoding="utf-8", errors="replace") as handle:
            text = handle.read()
        lines, whole = {}, set()
        for m in IGNORE.finditer(text):
            line = markup_scan.line_of(text, m.start())
            if not m.group("reason").strip():
                self.rep.add(
                    "WARN",
                    "DK0",
                    path,
                    line,
                    f"`product-ui: ignore{m.group('file') or ''} {m.group('id')}` without a reason silences nothing",
                )
            elif m.group("file"):
                whole.add(m.group("id"))
            else:
                lines.setdefault(m.group("id"), set()).update({line, line + 1})
        self.lines_ok[path], self.file_ok[path] = lines, whole
        self.code[path] = blank_comments(text, os.path.splitext(path)[1].lower())

    def ignored_anywhere(self, cid):
        return any(cid in ids for ids in self.file_ok.values())

    def report(self, cid, path, index, message):
        """A finding at an offset of a loaded file."""
        line = markup_scan.line_of(self.code[path], index)
        if cid not in self.file_ok.get(path, ()) and line not in self.lines_ok.get(
            path, {}
        ).get(cid, ()):
            self.rep.add("ERROR", cid, path, line, message)

    def report_whole(self, cid, where, message):
        """A finding on the project as a whole, which `ignore-file` in any file silences."""
        if not self.ignored_anywhere(cid):
            self.rep.add("ERROR", cid, where, 0, message)


def check_dk1(scan, main):
    for path in main:
        code = scan.code[path]
        if "BrowserWindow" not in code:
            continue
        for m in re.finditer(r"\bwebPreferences\s*:", code):
            span = object_after(code, m)
            if not span:
                continue
            for pref in WEB_PREFERENCE.finditer(code, *span):
                if UNSAFE[pref.group("name")] == pref.group("value"):
                    scan.report(
                        "DK1",
                        path,
                        pref.start(),
                        f"webPreferences sets `{pref.group('name')}: {pref.group('value')}`; "
                        "the window keeps contextIsolation true, sandbox true, nodeIntegration false and webSecurity on",
                    )
