#!/usr/bin/env python3
"""product-ui: deterministic (non-LLM) checks on the words in an interface.

Standard library only. Reads the strings a user will see out of markup and message
catalogs, sorts each one into a kind (button, label, heading, error, tooltip,
placeholder, link, prose), and runs the checks that belong to that kind. The source
of record for these rules is references/ui-copy.md; change that file first when a
check or a threshold changes.

Errors mean the string contradicts something the project settled in tokens.json under
`voice`, or carries no information. Warnings mean it departs from what the skill
recommends and a reason may exist.

Prose-shaped strings get C1 (as a warning), C2, C9, C10, C12 and C15's click here /
lorem ipsum pattern here, and belong to textlint for the rest. C11 reads buttons,
labels, errors, placeholders, tooltips and navigation items. --emit-prose writes the Japanese
ones out as one paragraph each, with the command table's labels (command-set.ts) left out, for that run. C17 reads the element text inside a navigation
block, and runs only where tokens.json sets meta.structure to "ooui"; C18 and C19
read the same mark. C21 runs only where tokens.json carries a meta.name.

Script files (.ts, .js, .mjs) outside the catalog directories are read too, through
ts_strings.py: the entries keyed title, label, text and the like, and any string with
Japanese characters. So are the string literals in the script of a .tsx, .jsx, .vue,
.svelte or .astro file. C10 skips script and catalog files that hold sample data
(a path segment or file stem such as mock, sample, fixture, seed, data). C22 to C25, C31 and C32 are warnings on wording, C29 on filler in an
error and C30 on the case of an English button or heading against voice.case; C26 runs where
voice.lang is "ja"; C27 is an error: a testimonial, a customer count, a "No.1" or (on
an lp surface) a figure or rating passes only when the brief's `## Proof` section holds
it. The brief is ui-brief.md beside tokens.json unless --brief names another file.

C33 to C36 read the label forms the pattern library fixes (references/patterns.md): C33 a
collection heading ending in 一覧, C34 a column header of 状況 or 状態 alone, C35 an empty
state's title in another form than the pattern's, and C36 a label the label register lists
(assets/label_register.ja.md, then label-register.md beside tokens.json, which the project grows).

CLI:
    python check_copy.py <path>... [--tokens tokens.json] [--brief ui-brief.md]
                         [--emit-prose out.md] [--json]

A finding ruled on and kept is silenced from the markup itself:
    product-ui: ignore C13 <reason>        the line before, or the same line
    product-ui: ignore-file C12 <reason>   anywhere in the file
A form with no reason is reported as C0 and silences nothing. Catalogs (.json)
carry no comments; voice.allow covers a catalog term for C10, a catalog label
for C13 and a navigation item for C17, and a catalog string for C18, C19 and C21;
a catalog string any other check reports is rewritten.

Exit codes: 0 = PASS (no errors; warnings are allowed), 1 = FAIL (one or more errors).
"""

import argparse
import json
import os
import sys

from copy_label_checks import (  # noqa: E402
    check_choon,
    check_headings,
    check_register,
    check_string,
)
from copy_markup import collect, in_dirs, rendered_length_text  # noqa: E402
from copy_patterns import PROMOTIONAL_DIRS, Report  # noqa: E402
from copy_tokens import (  # noqa: E402
    check_column_headers,
    check_empty_states,
    check_label_register,
    find_tokens,
    load_choon_pairs,
    load_register,
    load_tokens,
    sentence_shaped,
)
from copy_wording_checks import (  # noqa: E402
    check_aphorisms,
    check_latin,
    check_proof,
    check_stock,
    check_wording,
    load_proof,
    stock,
    token_surface,
)

# --- classification -------------------------------------------------------


# --- extraction -----------------------------------------------------------


# --- checks ---------------------------------------------------------------


# --- C22 to C27 --------------------------------------------------------------


# --- driver ---------------------------------------------------------------


def run(roots, tokens_path, brief_path=None):
    if isinstance(roots, str):
        roots = [roots]
    rep = Report()
    files, strings, rep.suppress = collect(roots)
    voice, structure, name, tokens_used = load_tokens(tokens_path or find_tokens(roots))
    surface = token_surface(tokens_used) if tokens_used else None
    if not brief_path and tokens_used:
        brief_path = os.path.join(
            os.path.dirname(os.path.abspath(tokens_used)), "ui-brief.md"
        )
    proof = load_proof(brief_path)

    def lp_of(path):
        return surface == "lp" if surface else in_dirs(path, PROMOTIONAL_DIRS)

    name = name.strip() if isinstance(name, str) and len(name.strip()) >= 2 else None

    for item in [s for s in strings if s.kind == "suppression"]:
        rep.findings.append(
            {
                "severity": "WARN",
                "id": "C0",
                "file": item.path,
                "line": item.line,
                "message": "suppression carries no reason, so it suppresses nothing",
            }
        )
    strings = [s for s in strings if s.kind != "suppression"]
    for item in strings:
        check_string(item, voice, structure, rep, name, lp_of(item.path))
        check_wording(item, rep, lp_of(item.path))
        check_latin(item, voice, name, rep)
        check_proof(item, proof, lp_of(item.path), rep)
    check_stock(strings, rep)
    check_aphorisms(strings, rep)
    check_headings(strings, rep)
    check_register([s for s in strings if s.japanese], rep)
    check_choon(strings, load_choon_pairs(), voice.get("katakana_choon", "jtf"), rep)
    check_column_headers(files, rep)
    check_empty_states(files, rep)
    check_label_register(strings, load_register(tokens_used), voice, rep)

    if not stock():
        rep.add(
            "WARN",
            "C22",
            roots[0],
            0,
            "assets/stock_words.json が読めず、C22 から C25、C27、C31、C32 の語彙の検査を飛ばした",
        )
    if not tokens_used:
        rep.add(
            "WARN",
            "C10",
            roots[0],
            0,
            "tokens.json が見つからず、用語辞書の検査 (C10)、"
            "ナビゲーション項目の検査 (C17)、製品名の検査 (C21) を飛ばした",
        )
    return rep, files, strings, tokens_used


def main():
    parser = argparse.ArgumentParser(
        description="Check the words in a product-ui interface."
    )
    parser.add_argument("path", nargs="+", help="files or directories to check")
    parser.add_argument(
        "--tokens", help="path to tokens.json (found automatically otherwise)"
    )
    parser.add_argument(
        "--brief", help="path to ui-brief.md (ui-brief.md beside tokens.json otherwise)"
    )
    parser.add_argument(
        "--emit-prose", help="write prose-shaped strings here for textlint"
    )
    parser.add_argument(
        "--json", action="store_true", help="emit machine-readable output"
    )
    args = parser.parse_args()

    missing = [p for p in args.path if not os.path.exists(p)]
    if missing:
        print(f"FAIL: no such path: {', '.join(missing)}", file=sys.stderr)
        return 1

    rep, files, strings, tokens_used = run(args.path, args.tokens, args.brief)

    # Sentences reach textlint: prose and error messages, with the strings of sample-data files left out.
    # The command table's labels (command-set.ts) are words of the brief's `## Command set`, not sentences.
    # A blank line follows each string, so that a prose linter reads one paragraph for each.
    # A placeholder of a template literal reads as 〇〇. An error message goes out whatever its shape; a `prose` string
    # goes out when it ends in 。, ？, ！, ? or !, or runs to 20 characters or more, which leaves the labels out.
    prose = [
        s
        for s in strings
        if s.kind in ("prose", "error")
        and s.japanese
        and not s.sample
        and os.path.basename(s.path) != "command-set.ts"
        and (s.kind == "error" or sentence_shaped(s.text))
    ]
    prose_lines = []
    if args.emit_prose:
        with open(args.emit_prose, "w", encoding="utf-8", newline="\n") as handle:
            for number, item in enumerate(prose, start=1):
                handle.write(
                    rendered_length_text(item.text).replace("\n", " ") + "\n\n"
                )
                prose_lines.append(
                    {
                        "line": 2 * number - 1,
                        "file": item.path,
                        "key": item.key,
                        "source_line": item.line,
                    }
                )

    status = "FAIL" if rep.errors else "PASS"

    if args.json:
        print(
            json.dumps(
                {
                    "status": status,
                    "tokens": tokens_used,
                    "files_checked": len(files),
                    "strings_checked": len(strings),
                    "error_count": len(rep.errors),
                    "warning_count": len(rep.warnings),
                    "findings": rep.findings,
                    "prose_lines": prose_lines,
                },
                indent=2,
                ensure_ascii=False,
            )
        )
    else:
        for item in rep.findings:
            print(
                f"{item['severity']:5} [{item['id']}] {item['file']}:{item['line']}: {item['message']}"
            )
        print(
            f"{status}: {len(files)} file(s), {len(strings)} string(s), "
            f"{len(rep.errors)} error(s), {len(rep.warnings)} warning(s)"
        )

    return 1 if rep.errors else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(
        encoding="utf-8"
    )  # a cp932 or cp1252 console cannot print Japanese
    sys.stderr.reconfigure(encoding="utf-8")
    sys.exit(main())
