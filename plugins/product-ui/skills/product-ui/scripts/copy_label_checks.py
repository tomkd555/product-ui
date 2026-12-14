"""The checks on labels, buttons, errors, registers, headings and long vowels."""

import re

from copy_extract import C1, C2, C3, C4, C5_BARE
from copy_markup import (
    BUDGET,
    C1_ERROR_KINDS,
    C5_NAMED,
    C6,
    C6_FIX,
    C6_SOFT,
    C7,
    C8,
    C11,
    C11_KINDS,
    C12_PLAIN,
    C12_POLITE,
    C13,
    C15_BARE_MORE,
    C15_EXACT,
    C15_PATTERN,
    C16,
    C16_FIX,
    C16_VAGUE,
    C17_BROWSE,
    C17_EN,
    C17_JA,
    C18,
    C29_BARE,
    C29_PLEASE,
    JA_CHAR,
    check_heading_names,
    check_terms,
    feature_shape,
    in_dirs,
    width,
)
from copy_patterns import LABEL_KINDS, PRECISION_DIRS


def check_string(item, voice, structure, rep, name=None, lp=False):
    text = item.text
    allow = set(voice.get("allow") or [])

    if (
        structure == "ooui"
        and item.nav
        and text not in allow
        and not C17_BROWSE.search(text)
        and (C17_JA.search(text) or C17_EN.search(text))
    ):
        rep.add(
            "ERROR",
            "C17",
            item.path,
            item.line,
            f"ナビゲーション項目がタスクの名前になっている: {text!r}. "
            "オブジェクトの名前を書き、アクションはそのオブジェクトのビューに移す",
        )

    if item.kind == "heading" and text.lower() in C18 and text not in allow:
        rep.add(
            "WARN",
            "C18",
            item.path,
            item.line,
            f"generic label {text!r}; name the object or the task it governs",
        )
    elif (item.kind == "heading" or item.nav) and text not in allow and not lp:
        shape = feature_shape(text)
        if shape:
            rep.add(
                "WARN",
                "C19",
                item.path,
                item.line,
                f"feature-shaped label {text!r} ({shape}); name the object or the task it governs",
            )
    check_heading_names(name, item, text, allow, rep)

    if C1.search(text):
        rep.add(
            "ERROR" if item.kind in C1_ERROR_KINDS else "WARN",
            "C1",
            item.path,
            item.line,
            f"冗長な言い回し: {text!r}. 「することができます」→「できます」、「〜を行う」「〜を実行する」→「〜する」",
        )
    if C2.search(text):
        rep.add(
            "ERROR",
            "C2",
            item.path,
            item.line,
            f"敬語が過剰: {text!r}. 「確認してください」の形まで下げる",
        )

    check_terms(text, allow, voice, item, rep)

    if C15_PATTERN.search(text) or C15_PATTERN.search(item.name):
        rep.add("ERROR", "C15", item.path, item.line, f"empty label: {text!r}")

    if (item.kind in C11_KINDS or item.nav) and not lp:
        bare = text
        for term in [name, *allow]:
            bare = bare.replace(term, "") if term else bare
        key = (item.key or "").lower()
        if C11.search(bare) and "success" not in key and "toast" not in key:
            rep.add(
                "WARN",
                "C11",
                item.path,
                item.line,
                f"感嘆符: {text!r}. 成功を伝えるトーストだけに使う",
            )

    check_case(item, voice, name, rep)

    if item.kind not in LABEL_KINDS:
        return

    check_action_labels(item, text, rep)

    check_label_wording(item, text, rep, allow)


def check_action_labels(item, text, rep):
    """C3 to C7 on a button, a link, an error message or a field label."""
    if item.kind == "button" and C3.search(text):
        rep.add(
            "ERROR",
            "C3",
            item.path,
            item.line,
            f"ボタンラベルが丁寧形: {text!r}. 動詞の終止形で書く",
        )

    if item.kind == "button" and C4.match(text):
        rep.add(
            "WARN",
            "C4",
            item.path,
            item.line,
            f"サ変動詞の「する」: {text!r} → {text[:-2]!r}",
        )

    if item.kind == "link" and (text in C5_BARE or not C5_NAMED.search(text)):
        if text in C5_BARE and item.alone is not False:
            rep.add(
                "ERROR",
                "C5",
                item.path,
                item.line,
                f"リンクの文言が {text!r} だけで、移動先が分からない",
            )
        elif text in C5_BARE:
            rep.add(
                "WARN",
                "C5",
                item.path,
                item.line,
                f"文中の「こちら」: {text!r}. 移動先が分かる言葉に言い換えられないか",
            )
        elif "こちら" in text:
            rep.add(
                "WARN",
                "C5",
                item.path,
                item.line,
                f"文中の「こちら」: {text!r}. 移動先が分かる言葉に言い換えられないか",
            )

    if item.kind == "error" and not in_dirs(item.path, PRECISION_DIRS):
        if C6.search(text):
            rep.add(
                "ERROR",
                "C6",
                item.path,
                item.line,
                f"利用者に何も伝えないエラー: {text!r}. 事象・原因・対処を書く",
            )
        elif C6_SOFT.search(text) and not C6_FIX.search(text):
            rep.add(
                "ERROR",
                "C6",
                item.path,
                item.line,
                f"対処が書かれていないエラー: {text!r}",
            )

    if item.kind == "label" and C7.search(text):
        rep.add(
            "ERROR",
            "C7",
            item.path,
            item.line,
            f"ラベルが文になっている: {text!r}. 項目名だけを書く",
        )


def check_label_wording(item, text, rep, allow):
    """C8, C13, C14 and C15 on one label string."""
    # 「店舗はありません。」 under a `title` key is the empty state's sentence (patterns/state.empty.json), which keeps its 句点.
    if (
        item.kind in ("button", "label", "heading")
        and C8.search(text)
        and not (
            item.kind == "heading"
            and re.search(r"(?:ありません|ございません|ませんでした)。$", text)
        )
    ):
        rep.add(
            "WARN" if item.kind == "heading" else "ERROR",
            "C8",
            item.path,
            item.line,
            f"{item.kind} の末尾に句読点: {text!r}",
        )

    if item.kind == "button" and text in C13 and text not in allow:
        rep.add(
            "WARN",
            "C13",
            item.path,
            item.line,
            f"何をするか分からないボタン: {text!r}. 操作の名前をそのまま書く",
        )

    budget = BUDGET.get(item.kind)
    if budget and width(text) > budget and not item.option and not item.disclosure:
        rep.add(
            "WARN",
            "C14",
            item.path,
            item.line,
            f"{item.kind} が {width(text):g} 全角で、目安の {budget} を超える: {text!r}",
        )

    lowered = re.sub(r"\W+$", "", item.name.lower())
    if item.kind in ("button", "link", "heading") and not C15_PATTERN.search(item.name):
        if lowered.startswith("are you sure") or lowered in C15_EXACT:
            rep.add(
                "ERROR",
                "C15",
                item.path,
                item.line,
                f"empty label: {item.name!r}. Name what the action does",
            )
        elif lowered in C15_BARE_MORE:
            rep.add(
                "WARN",
                "C15",
                item.path,
                item.line,
                f"link text {item.name!r} names no target; say what it opens",
            )

    check_error_wording(item, text, rep)


def check_error_wording(item, text, rep):
    """C16 and C29 on an error message."""
    if item.kind == "error" and not in_dirs(item.path, PRECISION_DIRS):
        found = C16.search(text)
        if found:
            rep.add(
                "ERROR",
                "C16",
                item.path,
                item.line,
                f"word to keep out of errors {found.group(0)!r}: {text!r}",
            )
        elif C16_VAGUE.search(text) and not C16_FIX.search(text):
            rep.add(
                "ERROR",
                "C16",
                item.path,
                item.line,
                f"error with no next step: {text!r}",
            )

    if item.kind == "error" and not in_dirs(item.path, PRECISION_DIRS):
        if C29_PLEASE.search(text) or text.lower() in C29_BARE:
            rep.add(
                "WARN",
                "C29",
                item.path,
                item.line,
                f'filler in error {text!r}; drop "please" and the bare "required", say what to enter',
            )


def check_case(item, voice, name, rep):
    """C30 - an English button or heading of two or more words against voice.case."""
    case = voice.get("case")
    text = item.text
    if (
        case not in ("sentence", "title")
        or item.kind not in ("button", "heading")
        or JA_CHAR.search(text)
    ):
        return
    words = text.split()
    if len(words) < 2:
        return
    terms = voice.get("terms") or {}
    known = {
        w.lower()
        for phrase in [name or "", *terms, *terms.values(), *(voice.get("allow") or [])]
        for w in phrase.split()
    }
    for word in words[1:] if case == "sentence" else words:
        bare = word.strip(".,:;!?()\"'")
        if not bare.isalpha() or bare.lower() in known:
            continue
        if (case == "sentence" and bare[0].isupper() and not bare.isupper()) or (
            case == "title" and bare.islower() and len(bare) >= 5
        ):
            rep.add(
                "WARN",
                "C30",
                item.path,
                item.line,
                f"{item.kind} {text!r} breaks voice.case {case!r} at {bare!r}",
            )
            return


def check_register(strings, rep):
    """C12 — 敬体 and 常体 in one file."""
    by_file = {}
    for item in strings:
        by_file.setdefault(item.path, []).append(item)
    for path, items in by_file.items():
        polite = [i for i in items if C12_POLITE.search(i.text)]
        plain = [i for i in items if C12_PLAIN.search(i.text)]
        if polite and plain:
            rep.add(
                "WARN",
                "C12",
                path,
                plain[0].line,
                f"敬体と常体が混ざる: {polite[0].text!r} と {plain[0].text!r}",
            )


def check_headings(strings, rep):
    """C20 - the same heading text twice in one file, outside the containers that stay out of sight and
    the sample-data files, where two records may share a title."""
    first = {}
    for item in sorted(
        (i for i in strings if i.kind == "heading" and not i.hidden and not i.sample),
        key=lambda i: i.line,
    ):
        key = (item.path, item.text)
        if key not in first:
            first[key] = item.line
        else:
            rep.add(
                "WARN",
                "C20",
                item.path,
                item.line,
                f"duplicate heading {item.text!r}, first at line {first[key]}; "
                "one name for two places makes the reader unsure which one they are on",
            )


def check_choon(strings, pairs, preferred, rep):
    """C9 — both forms of a 長音 pair present anywhere in the project."""
    seen = {}
    for item in strings:
        for short, long in pairs:
            for form in (short, long):
                # 「ユーザ」 is a substring of 「ユーザー」 and 「ユーザビリティ」, so the
                # short form only counts where no katakana follows it.
                for found in re.finditer(re.escape(form), item.text):
                    tail = item.text[found.end() : found.end() + 1]
                    if form == short and re.match(r"[ァ-ヶー]", tail):
                        continue
                    seen.setdefault((short, long), {}).setdefault(form, item)
    for (short, long), forms in seen.items():
        if len(forms) == 2:
            item = forms[short]
            # wordrabbit drops the 長音 from a word of five characters or more,
            # counted with the 長音; every other setting keeps it.
            pick = short if preferred == "wordrabbit" and len(long) >= 5 else long
            rep.add(
                "ERROR",
                "C9",
                item.path,
                item.line,
                f"表記ゆれ: {short!r} と {long!r} が同じプロジェクトに出る。"
                f"katakana_choon={preferred!r} なら {pick!r} に揃える",
            )


_STOCK = {}
