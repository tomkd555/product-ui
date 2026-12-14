"""Reading tokens.json and the register, and the checks of column headers and empty states."""

import json
import os
import re

from copy_markup import (
    C34_HEADER,
    C35_EN,
    C35_JA,
    PROJECT_REGISTER,
    REGISTER_FILE,
    rendered_length_text,
)
from copy_patterns import LABEL_KINDS, MARKUP_EXT
from ts_strings import line_of


def find_tokens(roots):
    base = os.path.commonpath([os.path.abspath(r) for r in roots])
    if os.path.isfile(base):
        base = os.path.dirname(base)
    for _ in range(4):
        candidate = os.path.join(base, "tokens.json")
        if os.path.isfile(candidate):
            return candidate
        parent = os.path.dirname(base)
        if parent == base:
            break
        base = parent
    return None


def load_tokens(path):
    """Return (voice, meta.structure, meta.name, path); path is None when no file was read."""
    if not path or not os.path.isfile(path):
        return {}, None, None, None
    try:
        with open(path, encoding="utf-8") as handle:
            doc = json.load(handle)
    except (OSError, json.JSONDecodeError):
        return {}, None, None, None
    meta = doc.get("meta") or {}
    return doc.get("voice") or {}, meta.get("structure"), meta.get("name"), path


def load_choon_pairs():
    here = os.path.dirname(os.path.abspath(__file__))
    seed = os.path.join(here, "..", "assets", "voice_terms.ja.json")
    try:
        with open(seed, encoding="utf-8") as handle:
            return [tuple(pair) for pair in json.load(handle).get("choon_pairs", [])]
    except (OSError, json.JSONDecodeError, ValueError):
        return []


def check_column_headers(files, rep):
    """C34 - a column header of 状況 or 状態 alone."""
    for path in files:
        if os.path.splitext(path)[1].lower() not in MARKUP_EXT:
            continue
        with open(path, encoding="utf-8", errors="replace") as handle:
            body = handle.read()
        for m in C34_HEADER.finditer(body):
            rep.add(
                "WARN",
                "C34",
                path,
                line_of(body, m.start()),
                f"column header {m.group('text')!r} alone; head a status column ステータス, "
                "or 〇〇状況 when the table has several (SmartHR, よくあるテーブル)",
            )


def check_empty_states(files, rep):
    """C35 - an empty state's title in another form than the pattern's."""
    import markup_scan  # the element scanner the pattern checks share

    for path in files:
        if os.path.splitext(path)[1].lower() not in MARKUP_EXT:
            continue
        with open(path, encoding="utf-8", errors="replace") as handle:
            body = handle.read()
        if "state.empty" not in body:
            continue
        els = markup_scan.scan(body)
        roots = [e for e in els if e["pattern"]]
        for el in els:
            own = markup_scan.owner(el, roots) if el["slot"] == "title" else None
            if not own or own["pattern"] != "state.empty":
                continue
            inner = body[el["open_end"] : el["end"]]
            inner = re.sub(r"</?[A-Za-z][^<>]*>", "", inner)
            if "{" in inner or not inner.strip():
                continue
            text = inner.strip()
            if not (C35_JA.match(text) or C35_EN.match(text)):
                rep.add(
                    "WARN",
                    "C35",
                    path,
                    line_of(body, el["start"]),
                    f"empty state {text!r}; before first use 「{{object}}はありません。」, "
                    "after a filter 「該当する{object}はありません。」 (references/patterns.md, state.empty)",
                )


def load_register(tokens_used):
    """Rows (pattern, instead, why, source) of the shipped label register and the project's own."""
    paths = [
        os.path.join(
            os.path.dirname(os.path.abspath(__file__)), "..", "assets", REGISTER_FILE
        )
    ]
    if tokens_used:
        paths.append(
            os.path.join(
                os.path.dirname(os.path.abspath(tokens_used)), PROJECT_REGISTER
            )
        )
    rows = []
    for path in paths:
        if not os.path.isfile(path):
            continue
        with open(path, encoding="utf-8") as handle:
            for line in handle:
                line = line.strip()
                if not line.startswith("|") or re.match(r"^\|\s*-{3,}", line):
                    continue
                cells = [
                    c.strip().replace("\\|", "|")
                    for c in re.split(r"(?<!\\)\|", line.strip("|"))
                ]
                if len(cells) < 3 or cells[0] in ("Pattern", ""):
                    continue
                try:
                    rows.append(
                        (
                            re.compile(cells[0]),
                            cells[1],
                            cells[2],
                            os.path.basename(path),
                        )
                    )
                except re.error:
                    continue
    return rows


def check_label_register(strings, register, voice, rep):
    """C36 - a label the label register lists."""
    allow = set(voice.get("allow") or [])
    for item in strings:
        if item.kind not in LABEL_KINDS or item.text in allow:
            continue
        for pattern, instead, why, source in register:
            if pattern.search(item.text):
                rep.add(
                    "WARN",
                    "C36",
                    item.path,
                    item.line,
                    f"{item.text!r} is in the label register ({source}): {instead} {why}",
                )
                break


def sentence_shaped(text):
    """True for a string that ends in 。, ？, ！, ? or !, or has 20 characters or more."""
    text = rendered_length_text(text).strip()
    return text.endswith(("。", "？", "！", "?", "!")) or len(text) >= 20
