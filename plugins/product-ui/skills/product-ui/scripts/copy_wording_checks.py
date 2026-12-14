"""The checks of stock phrases, aphorisms, Latin script and proof."""

import json
import os
import re

from copy_label_checks import _STOCK
from copy_markup import rendered_length_text
from copy_patterns import JAPANESE


def stock():
    """The compiled word lists of assets/stock_words.json; empty when the file cannot be read."""
    if _STOCK:
        return _STOCK
    here = os.path.dirname(os.path.abspath(__file__))
    try:
        with open(
            os.path.join(here, "..", "assets", "stock_words.json"), encoding="utf-8"
        ) as handle:
            raw = json.load(handle)
        flags = re.IGNORECASE
        proof = raw["proof"]
        english, japanese = raw["english_stock"], raw["japanese_stock"]
        bare = set(english.get("bare_stem", []))
        _STOCK.update(
            english=[
                (
                    w,
                    re.compile(
                        rf"\b{re.escape(w)}(?:{'' if w in bare else 's|es|'}d|ed|ing|ly)?\b",
                        flags,
                    ),
                )
                for w in english["words"]
            ],
            english_per_file=english.get("min_distinct_per_file", 3),
            english_per_string=english.get("min_distinct_per_string", 2),
            ja_words=japanese["words"],
            ja_exempt=japanese.get("exempt_before", {}),
            ja_per_file=japanese.get("min_distinct_per_file_outside_headings", 2),
            templates=[
                re.compile(p, flags) for p in raw["headline_templates"]["patterns"]
            ],
            np_en=[
                re.compile(p, flags) for p in raw["negative_parallelism"]["english"]
            ],
            np_ja=raw["negative_parallelism"]["japanese"],
            triad_chars=raw["triad"]["max_chars"],
            triad_part=raw["triad"]["max_part_chars"],
            theater=re.compile(r"\b(\w+)\s+theater\b", flags),
            theater_heads=set(raw["theater"]["dismissive_heads"]),
            not_a=re.compile(raw["aphoristic_cadence"]["not_a"]),
            rebuttal=re.compile(raw["aphoristic_cadence"]["short_rebuttal"]),
            aphorisms_per_file=raw["aphoristic_cadence"]["min_per_file"],
            assertions=[re.compile(p, flags) for p in proof["assertions"]],
            figure=re.compile(proof["figure"]),
            rating=re.compile(proof["rating"]),
            marketing=re.compile(
                "|".join(re.escape(w) for w in proof["marketing_words"]), flags
            ),
            jobs=re.compile("|".join(re.escape(w) for w in proof["job_titles"]), flags),
        )
    except (OSError, ValueError, KeyError, re.error):
        _STOCK.clear()
    return _STOCK


TESTIMONIAL_QUOTE = re.compile(
    r"[「\"“『].{4,}?[」\"”』]\s*(?:[—―–－]|\s-)\s*(?P<name>\S.*)$"
)


LATIN_PERSON = re.compile(r"[A-Z][a-z]+ [A-Z][a-z]+,\s*\S")


FIGURE_UNIT = re.compile(r"\s*(?:\+|%|％|[A-Za-z]+|[社名倍])")


NAME_HONORIFIC = re.compile(
    r"(?P<name>[^\s様さん]{1,10}(?:\s[^\s様さん]{1,10})?)(?:様|さん)"
)


TRIAD_SENTENCES = re.compile(
    r"(?<=[。！？])|(?<!\bInc\.)(?<!\bCo\.)(?<!\bLtd\.)(?<!\bCorp\.)(?<!\bNo\.)(?<!\bVol\.)(?<!\betc\.)(?<=[.!?])\s+",
    re.IGNORECASE,
)


TRIAD_NOT = re.compile(r"©|®|\(c\)|all rights reserved", re.IGNORECASE)


TRIAD_PREDICATE = re.compile(r"(です|ます|ました|ません|た|る|い)[。！？]?$")


TRIAD_EN = re.compile(r"[^,.。]{2,24}, [^,.。]{2,24}, (?:and )?[^,.。]{2,24}\.?")


TRIAD_JA = re.compile(r"[^、。]{1,16}、[^、。]{1,16}、そして[^、。]{1,16}。?")


def squash(text):
    return re.sub(r"(?<=\d),(?=\d)|\s", "", text).lower()


def is_triad(text, words):
    if len(rendered_length_text(text)) > words["triad_chars"] or TRIAD_NOT.search(text):
        return False
    parts = [p.strip() for p in TRIAD_SENTENCES.split(text) if p and p.strip()]
    if (
        len(parts) == 3
        and all(len(p) <= words["triad_part"] for p in parts)
        and not (
            JAPANESE.search(text) and any(TRIAD_PREDICATE.search(p) for p in parts)
        )
    ):
        return True
    return bool(TRIAD_EN.fullmatch(text) or TRIAD_JA.fullmatch(text))


# C31 and C32 are adapted from impeccable (Apache-2.0, pbakaus/impeccable @ df3a4abe); THIRD_PARTY_NOTICES.md lists the changes.
def check_wording(item, rep, lp):
    """C24, C25 and C32: negative parallelism, triads and theater framing, read string by string."""
    words = stock()
    if not words:
        return
    text = item.text
    if any(p.search(text) for p in words["np_en"]) or (
        (item.kind == "heading" or lp) and any(p in text for p in words["np_ja"])
    ):
        rep.add(
            "WARN",
            "C24",
            item.path,
            item.line,
            f"negative parallelism in {text!r}; state what the product is",
        )
    for found in words["theater"].finditer(text):
        if found.group(1).lower() in words["theater_heads"]:
            rep.add(
                "WARN",
                "C32",
                item.path,
                item.line,
                f"{found.group(0)!r} in {text!r} dismisses the practice as a show; say what it does or does not do",
            )
            break
    if item.kind in ("heading", "prose") and not item.sample and is_triad(text, words):
        rep.add(
            "WARN",
            "C25",
            item.path,
            item.line,
            f"three short clauses in {text!r}; keep the one that carries the claim",
        )


def ja_stock_hits(text, words):
    """The Japanese stock words in `text`; 「ワンストップ特例」 and the like are no hit."""
    hits = []
    for word in words["ja_words"]:
        exempt = tuple(words["ja_exempt"].get(word, ()))
        at = text.find(word)
        while at >= 0:
            if not (exempt and text.startswith(exempt, at + len(word))):
                hits.append(word)
                break
            at = text.find(word, at + 1)
    return hits


def check_stock(strings, rep):
    """C22 and C23: stock words and headline templates, judged over the file.

    C22 reports once per file, at 3 or more distinct English stock words in the file or 2 or more in
    one string. C23 reports a string of kind heading that holds a Japanese stock word or a headline
    template, and a string of another kind that holds a Japanese stock word where the file holds 2 or
    more distinct words and templates.
    """
    words = stock()
    if not words:
        return
    by_file = {}
    for item in strings:
        text = item.text
        english = [w for w, pattern in words["english"] if pattern.search(text)]
        ja = ja_stock_hits(text, words)
        templates = [
            m.group(0) for m in (t.search(text) for t in words["templates"]) if m
        ]
        if english or ja or templates:
            by_file.setdefault(item.path, []).append((item, english, ja, templates))
    for path, found in by_file.items():
        distinct_english = {w for _, english, _, _ in found for w in english}
        crowded = next(
            (entry for entry in found if len(entry[1]) >= words["english_per_string"]),
            None,
        )
        if crowded or len(distinct_english) >= words["english_per_file"]:
            item, english = (crowded or next(entry for entry in found if entry[1]))[:2]
            rep.add(
                "WARN",
                "C22",
                path,
                item.line,
                f"stock words {', '.join(map(repr, sorted(distinct_english)))} in this file, "
                f"the first in {item.text!r}; say what the product does in the words of its field",
            )
        distinct_ja = {h for _, _, ja, templates in found for h in [*ja, *templates]}
        for item, _, ja, templates in found:
            hits = (
                [*ja, *templates]
                if item.kind == "heading"
                else (ja if len(distinct_ja) >= words["ja_per_file"] else [])
            )
            if hits:
                rep.add(
                    "WARN",
                    "C23",
                    item.path,
                    item.line,
                    f"決まり文句 {', '.join(map(repr, hits))} が {item.text!r} に出る。"
                    "この製品だけに当てはまる言葉で書く",
                )


def check_aphorisms(strings, rep):
    """C31: three or more "Not a X. Y." or "X. Just Y." constructions in the strings of one file.

    Each string is read alone, so a construction never spans two elements. The two patterns can match the same
    sentence pair ("Not a tool. Just a platform."); such overlapping matches count once.
    """
    words = stock()
    if not words:
        return
    by_file = {}
    for item in strings:
        by_file.setdefault(item.path, []).append(item)
    for path, items in by_file.items():
        found = []
        for item in items:
            spans = sorted(
                m.span()
                for pattern in (words["not_a"], words["rebuttal"])
                for m in pattern.finditer(item.text)
            )
            merged = []
            for start, end in spans:
                if merged and start < merged[-1][1]:
                    merged[-1][1] = max(merged[-1][1], end)
                else:
                    merged.append([start, end])
            found += [(item, start, end) for start, end in merged]
        if len(found) < words["aphorisms_per_file"]:
            continue
        item, start, end = found[0]
        rep.add(
            "WARN",
            "C31",
            path,
            item.line,
            f"{len(found)} aphoristic constructions in this file, the first {item.text[start:end][:80]!r}; "
            "state what the product is and does",
        )


# The name of a language written in that language, as a language picker lists it.
LANGUAGE_NAMES = {
    "english",
    "deutsch",
    "français",
    "español",
    "italiano",
    "português",
    "nederlands",
    "bahasa indonesia",
    "tiếng việt",
}


def check_latin(item, voice, name, rep):
    """C26: a Latin-only button, label, heading, link or navigation string on a Japanese screen."""
    if str(voice.get("lang") or "").lower() != "ja":
        return
    text = item.text
    if not (item.kind in ("button", "label", "heading", "link") or item.nav):
        return
    if JAPANESE.search(text) or not re.search(r"[A-Za-z]{2,}", text):
        return
    letters = re.sub(r"[^A-Za-z]", "", text)
    if (
        letters.isupper() and len(letters) <= 4
    ) or text.strip().lower() in LANGUAGE_NAMES:
        return
    terms = voice.get("terms") or {}
    known = {w.lower() for w in [*terms, *terms.values(), *(voice.get("allow") or [])]}
    name_words = {w.lower() for w in re.findall(r"[A-Za-z]+", name or "")}
    if (
        text.lower() in known
        or {w.lower() for w in re.findall(r"[A-Za-z]+", text)} <= name_words
    ):
        return
    rep.add(
        "WARN",
        "C26",
        item.path,
        item.line,
        f"{item.kind} {text!r} is Latin letters only on a Japanese screen; write it in Japanese "
        "or list it in voice.terms or voice.allow",
    )


def proof_evidence(item, lp):
    """What the brief's Proof section must hold for this string to stand; [] when it is no proof."""
    words = stock()
    if not words:
        return []
    text = item.text
    found = []
    quote = TESTIMONIAL_QUOTE.search(text)
    if quote and (
        item.testimonial
        or NAME_HONORIFIC.search(quote.group("name"))
        or words["jobs"].search(quote.group("name"))
        or LATIN_PERSON.search(quote.group("name"))
        or re.search(r"氏", quote.group("name"))
    ):
        found.append(quote.group("name"))
    elif item.testimonial:
        honorific = NAME_HONORIFIC.search(text)
        if honorific and words["jobs"].search(text):
            found.append(honorific.group("name"))
    for pattern in words["assertions"]:
        match = pattern.search(text)
        if match:
            figure = match.groupdict().get("figure")
            if figure:
                unit = FIGURE_UNIT.match(text, match.end("figure"))
                figure += unit.group(0) if unit else ""
            found.append(figure or match.group(0))
    if lp:
        figure = words["figure"].search(text)
        if figure and words["marketing"].search(text):
            found.append(figure.group(0))
        rating = words["rating"].search(text)
        if rating:
            found.append(rating.group(0))
    return found


def holds(proof, evidence):
    """True when the squashed proof text holds the evidence; a figure only as a whole number."""
    needle = squash(evidence)
    if needle[:1].isdigit():
        return bool(re.search(r"(?<![\d.])" + re.escape(needle) + r"(?!\d)", proof))
    return needle.replace(",", "") in proof.replace(",", "")


def check_proof(item, proof, lp, rep):
    """C27 - a proof-shaped string the brief's Proof section does not hold."""
    evidence = proof_evidence(item, lp)
    missing = [e for e in evidence if not holds(proof, e)]
    if missing:
        rep.add(
            "ERROR",
            "C27",
            item.path,
            item.line,
            f"根拠のない実績・数値・声 {missing[0]!r}: {item.text!r}. "
            "ブリーフの Proof にある内容を使うか、この文言を削除する",
        )


def load_proof(path):
    """The squashed `## Proof` section of the brief at `path`; empty when there is none."""
    if not path or not os.path.isfile(path):
        return ""
    try:
        with open(path, encoding="utf-8") as handle:
            body = handle.read()
    except (OSError, UnicodeDecodeError):
        return ""
    section = re.search(
        r"^##[ \t]*Proof\b[^\n]*\n(.*?)(?=^##[ \t]|\Z)", body, re.MULTILINE | re.DOTALL
    )
    return (
        squash(re.sub(r"<!--.*?-->", "", section.group(1), flags=re.DOTALL))
        if section
        else ""
    )


def token_surface(path):
    """meta.surface of the tokens.json at `path`, lower-cased, or None."""
    try:
        with open(path, encoding="utf-8") as handle:
            surface = (json.load(handle).get("meta") or {}).get("surface")
    except (OSError, TypeError, AttributeError, json.JSONDecodeError):
        return None
    return surface.lower() if isinstance(surface, str) else None
