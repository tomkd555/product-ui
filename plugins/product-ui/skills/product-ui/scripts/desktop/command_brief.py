"""Reading the desktop sections of the brief and the profile's words and keys."""

import re

import conventions

SECTION_HEAD = re.compile(r"^## (?P<name>.+?)\s*$")


OPERATIONS_LINE = re.compile(r"^\s*-\s*Operations:\s*(?P<body>.*?)\s*$")


COLLAPSE_LINE = re.compile(r"^\s*-\s*Collapse:\s*(?P<body>.*?)\s*$")


PANE = re.compile(
    r"^(?P<title>.+?)\s+(?P<width>\d+)\s+(?P<min>\d+)-(?P<max>\d+)\s+(?P<state>open|closed)$"
)


SIZE = re.compile(r"^(?P<w>\d+)\s*x\s*(?P<h>\d+)$")


DOCUMENT_MINIMUM = re.compile(r"minimum width\s+(?P<px>\d+)")


KEY_TIP = re.compile(r"^[A-Z0-9]{1,3}$")


NONE_WORDS = ("", "none", "-", "—", "なし")


SECTION_TITLE = "Command set"


INTRO = (
    "Written by `scripts/patterns/resolve.py` from `## Commands`, `## File view` and the profile "
    "(`references/desktop.md`). Change those and run it again; an edit here is overwritten."
)


COLUMNS = (
    "Id",
    "Place",
    "Tab",
    "Group",
    "Command",
    "Size",
    "Action",
    "Keys",
    "Key tip",
    "Enabled when",
    "Runs",
)


SIZES = ("large", "small", "menu", "check")


OPERATIONS = (
    "new",
    "open",
    "save",
    "save-as",
    "close",
    "undo",
    "redo",
    "cut",
    "copy",
    "paste",
    "select-all",
    "delete",
    "export",
    "print",
    "find",
    "replace",
    "zoom",
)


WORD_ITEM = {
    "new": "words.new",
    "open": "words.open",
    "save": "words.save",
    "save-as": "words.save_as",
    "close": "words.close",
    "undo": "words.undo",
    "redo": "words.redo",
    "cut": "words.cut",
    "copy": "words.copy",
    "paste": "words.paste",
    "select-all": "words.select_all",
    "delete": "words.delete",
    "export": "words.export",
    "print": "words.print",
    "find": "words.search",
    "replace": "words.replace",
}


QUICK_ACCESS = ("save", "undo", "redo")


FILE_VIEW = ("new", "open", "save", "save-as", "print", "export", "close")


CLIPBOARD = (
    "クリップボード",
    (("paste", "large"), ("cut", "small"), ("copy", "small")),
)


EDITING = (
    "編集",
    (
        ("select-all", "small"),
        ("delete", "small"),
        ("find", "small"),
        ("replace", "small"),
    ),
)


HOME, VIEW, ZOOM_GROUP = "ホーム", "表示", "ズーム"


ZOOM_LABEL, FIT_LABEL, BACK_LABEL = "ズーム", "ウィンドウに合わせる", "戻る"


TAB_TIPS = {"ファイル": "F", "ホーム": "H", "挿入": "N", "表示": "W", "ヘルプ": "Y"}


FILE_TIPS = {
    "back": "B",
    "new": "N",
    "open": "O",
    "save": "S",
    "save-as": "A",
    "print": "P",
    "export": "E",
    "close": "C",
}


FILE_APP_TIPS = {"オプション": "T"}


RIBBON_TIPS = {
    "paste": "V",
    "cut": "X",
    "copy": "C",
    "select-all": "A",
    "delete": "D",
    "find": "FD",
    "replace": "R",
    "zoom": "Q",
    "zoom-fit": "J",
}


ENABLED = {
    "undo": "元に戻せる操作がある",
    "redo": "やり直せる操作がある",
    "cut": "文書内で範囲を選択している",
    "copy": "文書内で範囲を選択している",
    "delete": "文書内で範囲を選択している",
}


RUNS = {
    "new": "新しい文書を作る",
    "open": "文書を開く",
    "save": "文書を上書き保存する",
    "save-as": "文書に名前を付けて保存する",
    "close": "文書を閉じる",
    "undo": "直前の操作を元に戻す",
    "redo": "元に戻した操作をやり直す",
    "cut": "選択範囲を切り取る",
    "copy": "選択範囲をコピーする",
    "paste": "クリップボードの内容を貼り付ける",
    "select-all": "すべてを選択する",
    "delete": "選択範囲を削除する",
    "export": "文書を別の形式で書き出す",
    "print": "文書を印刷する",
    "find": "文書内を検索する",
    "replace": "文書内を置換する",
    "zoom": "表示倍率を選ぶ",
    "zoom-fit": "表示倍率をウィンドウに合わせる",
    "back": "文書に戻る",
}


WINDOW_DEFAULTS = (
    ("size", "1280x720"),
    ("minimum", "500x480"),
    ("title", None),
    ("left pane", "none"),
    ("right pane", "none"),
    ("document", "minimum width 200"),
    ("status bar", None),
)


FIXED_HEIGHTS = (
    ("title row height", 48),
    ("tab row height", 36),
    ("command area height", 112),
    ("status bar height", 28),
)


LATIN = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"


class CommandSetError(Exception):
    """A desktop section the brief does not settle."""


def find_section(lines, title):
    heads = [
        (i, SECTION_HEAD.match(line).group("name"))
        for i, line in enumerate(lines)
        if SECTION_HEAD.match(line)
    ]
    for n, (start, name) in enumerate(heads):
        if name.strip().lower() == title.lower():
            return start, heads[n + 1][0] if n + 1 < len(heads) else len(lines)
    return None


def table_rows(lines):
    """The data rows of the first Markdown table in lines, as lists of cells; an empty cell stays."""
    rows, seen_rule = [], False
    for line in lines:
        s = line.strip()
        if not s.startswith("|"):
            if rows or seen_rule:
                break
            continue
        cells = [c.strip() for c in s.strip("|").split("|")]
        if all(re.fullmatch(r":?-{3,}:?", c) for c in cells if c):
            seen_rule = True
            continue
        if seen_rule:
            rows.append(cells)
    return rows


def items(body):
    """The names of a comma-separated line, without backticks."""
    return [
        p.strip().strip("`")
        for p in re.split(r"[,、]", body or "")
        if p.strip().strip("`")
    ]


def cell(text):
    return text.replace("|", "/")


def norm_keys(text):
    """Keys as the profile writes them: `ctrl+g` becomes `Ctrl+G`."""
    out = []
    for part in text.split("+"):
        part = part.strip()
        low = part.lower()
        if low in ("ctrl", "shift", "alt"):
            out.append(low.capitalize())
        else:
            out.append(part.upper() if len(part) == 1 else part)
    return "+".join(out)


def key_list(text):
    """The keys a Keys cell holds; `none` and an empty cell hold none."""
    if text.strip() in NONE_WORDS:
        return []
    return [norm_keys(k) for k in re.split(r",\s*", text.strip()) if k.strip()]


def read_window(lines):
    """[(item, value)] of the `## Window` table; raises when the section is missing."""
    found = find_section(lines, "Window")
    if not found:
        raise CommandSetError(
            "a desktop brief needs a `## Window` section (references/desktop.md, The brief's desktop sections)"
        )
    return [
        (c[0], c[1])
        for c in table_rows(lines[found[0] + 1 : found[1]])
        if len(c) >= 2 and c[0] and not c[0].startswith("{{")
    ]


def read_commands(lines):
    """(rows, operations, collapse): the `## Commands` rows as dicts, the `- Operations:` names and the `- Collapse:` groups."""
    found = find_section(lines, "Commands")
    if not found:
        raise CommandSetError(
            "a desktop brief needs a `## Commands` section (references/desktop.md, The brief's desktop sections)"
        )
    body = lines[found[0] + 1 : found[1]]
    rows = []
    for n, c in enumerate(table_rows(body), 1):
        if not c or c[0].startswith("{{"):
            continue
        if len(c) < 8:
            raise CommandSetError(
                f"`## Commands` row {n} has {len(c)} columns; it takes 8 (Tab, Group, Command, Size, Keys, Key tip, Enabled when, Runs)"
            )
        tab, group, label, size, keys, tip, enabled, runs = c[:8]
        if not (tab and group and label):
            raise CommandSetError(
                f"`## Commands` row {n}: Tab, Group and Command are required"
            )
        if size not in SIZES:
            raise CommandSetError(
                f"`## Commands` row `{label}`: Size is one of {', '.join(SIZES)}, not `{size}`"
            )
        rows.append(
            {
                "tab": tab,
                "group": group,
                "label": label,
                "size": size,
                "keys": key_list(keys),
                "keytip": tip.strip().upper() if tip.strip() not in NONE_WORDS else "",
                "enabled": enabled or "always",
                "enabled_given": bool(enabled.strip()),
                "runs": runs,
            }
        )
    operations, collapse = [], []
    for line in body:
        m = OPERATIONS_LINE.match(line)
        if m:
            operations = items(m.group("body"))
        m = COLLAPSE_LINE.match(line)
        if m:
            collapse = items(m.group("body"))
    unknown = [o for o in operations if o not in OPERATIONS]
    if unknown:
        raise CommandSetError(
            f"`- Operations:` names {', '.join(unknown)}; the operations are {', '.join(OPERATIONS)}"
        )
    return rows, operations, collapse


def read_file_view(lines):
    """{item: page} of the `## File view` table; empty where the section is missing."""
    found = find_section(lines, "File view")
    if not found:
        return {}
    return {
        c[0]: (c[1] if len(c) > 1 else "")
        for c in table_rows(lines[found[0] + 1 : found[1]])
        if c and c[0] and not c[0].startswith("{{")
    }


def profile_keys(values):
    """[(keys, label, action)] of the profile's function keys and shortcuts."""
    out = []
    for item in ("keys.shortcuts", "keys.function"):
        for e in values.get(item) or []:
            out.append(
                (norm_keys(e.get("keys") or e.get("key")), e["label"], e["action"])
            )
    return out


def word_of(values, op):
    """The word of a window operation: the profile's, else the label of its shortcut."""
    word = values.get(WORD_ITEM[op])
    if word in (None, "", conventions.VOICE_TERMS):
        word = next(
            (label for _, label, action in profile_keys(values) if action == op), None
        )
    if not word:
        raise CommandSetError(
            f"the profile has no word for the operation `{op}`; set `{WORD_ITEM[op]}` in it"
        )
    return word


def keys_of(values, op):
    return [k for k, _, action in profile_keys(values) if action == op]
