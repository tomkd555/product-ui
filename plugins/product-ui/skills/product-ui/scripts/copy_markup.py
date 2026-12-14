"""The strings of one markup file, widths, and the checks of heading names and terms."""

import os
import re
import unicodedata

from copy_extract import (
    C5_BARE,
    alone_in_block,
    collect_attribute_strings,
    copy_elements,
    element_kind,
    extract_catalog,
    extract_component_script,
    extract_script,
    heading_strings,
    is_catalog,
    nav_spans,
    option_ids,
    prepare_markup,
    read_headings,
    read_paragraphs,
)
from copy_patterns import (
    ARIA_LABEL,
    CARVE_OUT,
    CATALOG_EXT,
    COMPONENT_EXT,
    DISCLOSURE,
    EXCLUDE_DIRS,
    EXCLUDE_FILE,
    MARKUP_EXT,
    SAMPLE_NAMES,
    SCRIPT_EXT,
    SCRIPT_SKIP,
    TAG,
    TESTIMONIAL_OPEN,
    Str,
    parse_suppressions,
)
from ts_strings import line_of


def extract_markup(body, path):
    body = prepare_markup(body, path)
    found = []
    spans = nav_spans(body)
    quotes = nav_spans(body, TESTIMONIAL_OPEN, skip_breadcrumb=False)
    options = option_ids(body)

    def in_nav(index):
        return any(start <= index < end for start, end in spans)

    def in_quote(index):
        return any(start <= index < end for start, end in quotes)

    headings, read = read_headings(body)
    heading_spans = [(head[0], head[1]) for head in headings]
    paragraphs = read_paragraphs(body)
    heading_spans += [(start, end) for start, end, _, _ in paragraphs]

    elements, flags = copy_elements(read, heading_spans, body, headings)

    found.extend(heading_strings(headings, body, path, flags, in_nav, in_quote))

    for start, _, text, offset in paragraphs:
        found.append(
            Str(
                text,
                "prose",
                path,
                line_of(body, start),
                nav=in_nav(start),
                offset=offset,
                testimonial=in_quote(start),
            )
        )

    for match in elements:
        text = match.group("text")
        tag = match.group("tag")
        attrs = match.group("attrs")
        kind, hidden, option = element_kind(tag, attrs, flags, match, options, body)
        aria = ARIA_LABEL.search(attrs)
        name = (
            aria.group("text")
            if aria
            else " ".join((text + " " + TAG.sub(" ", match.group("hidden"))).split())
        )
        alone = None
        if kind == "link" and text.strip() in C5_BARE:
            alone = alone_in_block(body, match.start(), match.end())
        found.append(
            Str(
                text,
                kind,
                path,
                line_of(body, match.start()),
                nav=in_nav(match.start()),
                offset=match.start("text"),
                testimonial=in_quote(match.start()),
                name=name,
                hidden=hidden,
                option=option,
                alone=alone,
                disclosure=kind == "button" and bool(DISCLOSURE.search(attrs)),
            )
        )

    collect_attribute_strings(body, path, found)
    return found


def collect(roots):
    """Return (files, strings, suppress). A file under the carve-out is skipped entirely."""
    files, strings, suppress = [], [], {}
    targets, base_of = [], {}
    for root in roots:
        if os.path.isfile(root):
            targets.append(root)
            # The sample-data test reads a file together with its folder: src/data/order.ts is data/order.ts.
            base_of.setdefault(
                root, os.path.dirname(os.path.dirname(os.path.abspath(root)))
            )
            continue
        # A folder named by a relative path keeps its own name in that test: src/data is data/.
        parent = os.path.dirname(os.path.normpath(root))
        top = parent if parent and not os.path.isabs(root) else root
        for base, dirs, names in os.walk(root):
            dirs[:] = [d for d in dirs if d not in EXCLUDE_DIRS]
            for name in names:
                targets.append(os.path.join(base, name))
                base_of.setdefault(targets[-1], top)

    for path in dict.fromkeys(targets):
        norm = path.replace("\\", "/")
        segments = {part.lower() for part in norm.split("/")}
        if segments & CARVE_OUT or EXCLUDE_FILE.search(os.path.basename(path)):
            continue
        ext = os.path.splitext(path)[1].lower()
        catalog = ext in CATALOG_EXT and is_catalog(norm)
        script = (
            ext in SCRIPT_EXT
            and not catalog
            and not SCRIPT_SKIP.search(os.path.basename(path))
        )
        if ext not in MARKUP_EXT and not catalog and not script:
            continue
        try:
            with open(path, encoding="utf-8") as handle:
                body = handle.read()
        except (OSError, UnicodeDecodeError):
            continue
        files.append(path)
        by_line, by_file, bare = parse_suppressions(body)
        suppress[path] = (by_line, by_file)
        for line in bare:
            strings.append(Str("", "suppression", path, line))
        if catalog:
            read = extract_catalog(body, path)
        elif script:
            read = extract_script(body, path)
        else:
            read = extract_markup(body, path)
            if ext in COMPONENT_EXT:
                # A literal the markup rules already read on the same line is not read twice.
                lines = {}
                for item in read:
                    lines.setdefault(item.line, []).append(item.text)
                read += [
                    item
                    for item in extract_component_script(body, path)
                    if not any(
                        item.text == text
                        or (item.text in text and len(text) <= len(item.text) + 6)
                        for text in lines.get(item.line, ())
                    )
                ]
        if ext in SCRIPT_EXT | CATALOG_EXT:
            rel = (
                os.path.relpath(path, base_of.get(path, "."))
                .replace("\\", "/")
                .lower()
                .split("/")
            )
            if (
                set(rel[:-1]) & SAMPLE_NAMES
                or os.path.splitext(rel[-1])[0] in SAMPLE_NAMES
            ):
                for item in read:
                    item.sample = True
        strings.extend(read)
    return files, strings, suppress


C5_NAMED = re.compile(r".+[はも]こちら$")  # 「ログインはこちら」 names its destination


C6 = re.compile(r"エラーが発生しました|に失敗しました|不正な|無効な")


C6_SOFT = re.compile(r"できませんでした")


C6_FIX = re.compile(r"[てで]ください|お試し|確認|もう一度|やり直")


C7 = re.compile(r"(してください|を入力|を選択|をご入力|をご選択)$")


C8 = re.compile(r"[。、]$")


C11 = re.compile(r"[!！]")


C12_POLITE = re.compile(r"(です|ます|ました|ません|でした)[。！]")


C12_PLAIN = re.compile(r"(である|であった|だった|だ)[。！]")


C13 = {"OK", "Ok", "ＯＫ", "確認", "送信", "実行", "はい", "いいえ", "進む", "完了"}


C15_PATTERN = re.compile(r"click here|lorem ipsum", re.IGNORECASE)


C15_EXACT = {"here", "read this", "submit", "confirm", "yes", "no"}


C15_BARE_MORE = {"learn more", "詳しく見る", "もっと見る"}


C16 = re.compile(
    r"\b(oops|uh-oh|whoops|sorry|invalid|illegal|forbidden|prohibited|you forgot)\b",
    re.IGNORECASE,
)


C16_VAGUE = re.compile(r"something went wrong", re.IGNORECASE)


C16_FIX = re.compile(r"\b(try|refresh|reload|retry|contact|check)\b", re.IGNORECASE)


C29_PLEASE = re.compile(r"\bplease\b", re.IGNORECASE)


C29_BARE = {"this field is required", "required"}


JA_CHAR = re.compile(r"[぀-ヿ一-鿿]")


C17_JA = re.compile(
    r"^新規|(する|します|を[^を]{1,8})$"
    r"|.(登録|作成|追加|編集|変更|削除|照会|入力|検索|出力|発行|送信)$"
)


C17_EN = re.compile(
    r"^(create|add|edit|register|delete|remove|search)\s+\S", re.IGNORECASE
)


# An item that opens a collection by a browsing verb names its object: 「求人を探す」, 「データベースから探す」.
C17_BROWSE = re.compile(r"(を|から|で)(探す|さがす|見る|みる|調べる|知る|読む)$")


# C18: a label that names nothing. Compared on the lower-cased trimmed text.
C18 = {"概要", "詳細", "情報", "管理", "各種", "overview", "details", "information"}


# C19: a label shaped like a feature. The class is kanji, hiragana, katakana and the 長音 mark.
C19_JA = re.compile(r"^[一-鿿ぁ-んァ-ヶー]{1,8}管理$")


C19_EN = re.compile(r"\b\w+ management$", re.IGNORECASE)


C33_JA = re.compile(r"一覧(画面)?$")


C33_EN = re.compile(r"\s+list$", re.IGNORECASE)


C34_HEADER = re.compile(
    r"<(?P<tag>th|TableHead|TableHeaderCell)\b[^<>]*>\s*(?P<text>状況|状態)\s*</(?P=tag)>"
)


C35_JA = re.compile(r"^(該当する)?\S.*はありません。$")


C35_EN = re.compile(r"^No\s.+(\syet)?\.$|^No\s.+\smatch(es)?\s.+\.$")


REGISTER_FILE = "label_register.ja.md"


PROJECT_REGISTER = "label-register.md"


BUDGET = {"button": 16, "label": 12, "tooltip": 80}


INTERPOLATION = re.compile(r"\$\{[^{}]*\}")


def rendered_length_text(text):
    """`text` with each `${...}` of a template literal as two full-width characters, the width a short value renders at."""
    return INTERPOLATION.sub("〇〇", text)


def width(text):
    """Length in 全角 units, white space collapsed: a wide character counts 1, a narrow one 0.5."""
    total = 0.0
    for char in " ".join(rendered_length_text(text).split()):
        total += 1.0 if unicodedata.east_asian_width(char) in "WFA" else 0.5
    return total


def in_dirs(path, names):
    return bool({p.lower() for p in path.replace("\\", "/").split("/")} & names)


def feature_shape(text):
    """The C19 pattern a text matches, or None."""
    if len(text) > 2 and text.endswith("機能"):
        return "ends with 機能"
    if C19_JA.match(text):
        return "an object name followed by 管理"
    if C19_EN.search(text):
        return "an object name followed by 'management'"
    return None


C1_ERROR_KINDS = {
    "button",
    "label",
    "heading",
    "link",
    "tooltip",
    "placeholder",
    "error",
}


C11_KINDS = {"button", "label", "error", "placeholder", "tooltip"}


def check_heading_names(name, item, text, allow, rep):
    """C21 on the product name inside a heading or a label, C33 on a collection heading that names the view."""
    if (
        name
        and item.kind in ("heading", "label")
        and name in text
        and len(text) > len(name)
        and text not in allow
    ):
        rep.add(
            "WARN",
            "C21",
            item.path,
            item.line,
            f"product name {name!r} inside {item.kind} {text!r}; the name appears only where "
            "the brief's `Brand area` lists it, so name the object or the task here",
        )

    if (
        item.kind == "heading"
        and text not in allow
        and (C33_JA.search(text) or C33_EN.search(text))
    ):
        rep.add(
            "WARN",
            "C33",
            item.path,
            item.line,
            f"collection heading {text!r} names the view; name the object, or the subset shown "
            "(references/patterns.md, labels)",
        )


def check_terms(text, allow, voice, item, rep):
    """C10 on a term the project names otherwise in voice.terms."""
    # A longer allowed word that holds a term (取引先注文番号 holds 注文) is read as that word.
    probe = text
    for word in sorted(allow, key=len, reverse=True):
        probe = probe.replace(word, " ")
    for term, replacement in (voice.get("terms") or {}).items():
        if term in allow or item.sample:
            continue
        if term in probe:
            rep.add(
                "ERROR",
                "C10",
                item.path,
                item.line,
                f"用語辞書にない語 {term!r} が {text!r} に出る。この製品では {replacement!r} を使う",
            )
