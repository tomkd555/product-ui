#!/usr/bin/env python3
"""product-ui: choose each section's pattern and fill its slots, deterministically.

Standard library only. Reads ui-brief.md: the `## Objects` table, and in each Composition
block the `- Job class:` line and the `- Sections:` list. For every section it looks the
pattern up in patterns/index.json, writes the id back into the section's line, and writes the
`## Slots` table: which property of the object each slot shows. It reads `meta.profile` and
`meta.profile_product` from the tokens.json beside the brief and writes the `## Conventions`
section: the keys, the words and the messages of that profile (references/profiles.md). Where that
tokens.json has `meta.surface: desktop` it also completes `## Window` and writes `## Command set`
after `## Conventions` (desktop/command_set.py, references/desktop.md). The
source of record for these rules is references/patterns.md; change that file first when a rule
changes.

The same brief and the same tokens.json give the same pattern ids, the same Slots table and the
same Conventions section on every run. A section
the table cannot decide stops the run with the question that decides it: nothing is guessed.

CLI:
    python resolve.py <ui-brief.md> [--check] [--json]

--check writes nothing and fails when the brief is not what a run would write.

Exit codes: 0 = resolved (or, with --check, up to date), 1 = a section cannot be resolved,
or (with --check) the brief is out of date.
"""

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(
    0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "profiles")
)
sys.path.insert(
    0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "desktop")
)
import command_set  # noqa: E402
import conventions  # noqa: E402
import library  # noqa: E402
from brief_sections import Stop  # noqa: E402
from section_slots import resolve  # noqa: E402


def load_conventions(brief):
    """The conventions of the tokens.json beside a brief: {"profile", "product", "rows", "values"}.

    `rows` is None when tokens.json names no profile; `values` then holds this skill's own. On a desktop surface the
    rows and the values carry the desktop adjustment (`conventions.desktop_rows`).
    """
    tokens = os.path.join(os.path.dirname(os.path.abspath(brief)), "tokens.json")
    try:
        pid, product, rows = conventions.for_tokens(tokens)
    except conventions.ProfileError as exc:
        raise Stop(str(exc))
    try:
        with open(tokens, encoding="utf-8") as handle:
            meta = (json.load(handle) or {}).get("meta") or {}
    except (OSError, ValueError, AttributeError):
        meta = {}
    if rows is not None and meta.get("surface") == "desktop":
        try:
            with open(brief, encoding="utf-8") as handle:
                help_listed = any(
                    "F1" in row["keys"]
                    for row in command_set.read_commands(handle.read().split("\n"))[0]
                )
        except (OSError, command_set.CommandSetError):
            help_listed = False
        rows = conventions.desktop_rows(rows, help_listed)
    return {
        "profile": pid,
        "product": product,
        "rows": rows,
        "surface": meta.get("surface"),
        "name": meta.get("name"),
        "values": {r["item"]: r["value"] for r in (rows or conventions.defaults())},
    }


def main():
    parser = argparse.ArgumentParser(
        description="Resolve each section of ui-brief.md to a pattern and its slots."
    )
    parser.add_argument("brief", help="path to ui-brief.md")
    parser.add_argument(
        "--check",
        action="store_true",
        help="write nothing; fail when the brief is out of date",
    )
    parser.add_argument(
        "--json", action="store_true", help="emit machine-readable output"
    )
    args = parser.parse_args()
    try:
        with open(args.brief, encoding="utf-8") as handle:
            text = handle.read()
    except FileNotFoundError:
        print(f"FAIL: no such file: {args.brief}", file=sys.stderr)
        return 1
    lines = text.split("\n")
    try:
        new_lines, results = resolve(
            lines,
            library.load_index(),
            library.load_library(),
            load_conventions(args.brief),
        )
    except Stop as exc:
        if args.json:
            print(
                json.dumps(
                    {"status": "FAIL", "question": str(exc)},
                    ensure_ascii=False,
                    indent=2,
                )
            )
        else:
            print(f"FAIL: {exc}")
        return 1
    new_text = "\n".join(new_lines)
    changed = new_text != text
    if args.check:
        status = "FAIL" if changed else "PASS"
    else:
        status = "PASS"
        if changed:
            with open(args.brief, "w", encoding="utf-8", newline="\n") as handle:
                handle.write(new_text)
    if args.json:
        print(
            json.dumps(
                {"status": status, "changed": changed, "sections": results},
                ensure_ascii=False,
                indent=2,
            )
        )
    else:
        for r in results:
            print(
                f"{r['screen']} / {r['section']}: {r['pattern'] or 'none'}"
                + (f" ({r['say']})" if r["say"] else "")
            )
        if args.check and changed:
            print(
                "FAIL: the brief differs from what resolve.py writes; run it without --check"
            )
        else:
            print(
                f"{status}: {len(results)} section(s)"
                + (", brief updated" if changed and not args.check else "")
            )
    return 1 if status == "FAIL" else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(
        encoding="utf-8"
    )  # a cp932 or cp1252 console cannot print Japanese
    sys.stderr.reconfigure(encoding="utf-8")
    sys.exit(main())
