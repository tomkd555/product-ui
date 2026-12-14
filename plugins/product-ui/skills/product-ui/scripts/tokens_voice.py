"""The checks of the voice."""

from tokens_colour import check_status
from tokens_meta import get


def check_voice(doc, rep):
    voice = get(doc, "voice")
    if not isinstance(voice, dict):
        rep.error(
            "T13",
            "voice",
            "required field is missing; settle the wording before any string is written",
        )
        return

    lang = voice.get("lang")
    if lang not in ("ja", "en"):
        rep.error("T13", "voice.lang", f"expected 'ja' or 'en', found {lang!r}")

    if lang == "ja":
        register = voice.get("register")
        if register not in ("敬体", "常体"):
            rep.error(
                "T14",
                "voice.register",
                f"expected '敬体' or '常体', found {register!r}",
            )
    elif lang == "en":
        case = voice.get("case")
        if case not in ("sentence", "title"):
            rep.error(
                "T15", "voice.case", f"expected 'sentence' or 'title', found {case!r}"
            )

    terms = voice.get("terms")
    if terms is None:
        rep.error(
            "T13",
            "voice.terms",
            "required field is missing (write {} when nothing is settled yet)",
        )
    elif not isinstance(terms, dict):
        rep.error(
            "T13",
            "voice.terms",
            "must be an object mapping a word to stop using to the word to use",
        )
    else:
        for key, value in terms.items():
            if key == value:
                rep.error("T16", f"voice.terms.{key}", "maps a word to itself")
            elif value in terms:
                rep.error(
                    "T16",
                    f"voice.terms.{key}",
                    f"replacement {value!r} is itself a key, so the check contradicts itself",
                )
        if not terms and lang == "ja":
            rep.warn(
                "T17",
                "voice.terms",
                "empty; settle the word for each operation the screens offer (references/ui-copy.md)",
            )

    choon = voice.get("katakana_choon")
    if choon is not None and choon not in ("jtf", "wordrabbit"):
        rep.error(
            "T13",
            "voice.katakana_choon",
            f"expected 'jtf' or 'wordrabbit', found {choon!r}",
        )

    allow = voice.get("allow")
    if allow is not None and not isinstance(allow, list):
        rep.error("T13", "voice.allow", "must be an array of strings")

    check_status(voice, rep)
