#!/usr/bin/env python3
"""product-ui: deterministic (non-LLM) checks that a built screen follows the conventions of its brief.

Standard library only. Reads the `## Conventions` section of ui-brief.md, which patterns/resolve.py
writes from the profile tokens.json names, and the attributes scaffold.py writes and the build keeps:
data-action on a control that runs an operation, data-key (or the kit's keyName) on a control a key
runs, data-confirm on the dialog before an operation, data-enter on an entry form, data-guard on a
control that takes one click per run, and the values the kit's parts take (requiredMark, useMessages).
The source of record for these rules is references/profiles.md; change that file first when a check
changes.

PF1 to PF7 mean the screen departs from the conventions: another word on an operation, a key the
section lacks, a registration without its confirmation, another required mark, an entry form that
keeps the browser's Enter, a message in another form or for another time, a registering control a
second click reaches. They are errors.

The brief is ui-brief.md beside the nearest tokens.json above the paths (up to three directories),
unless --brief names it. A brief without the section, or whose section holds `none`, gives no finding.
The scaffold/ directory beside the brief is skipped: it is the input.

CLI:
    python check_profile.py <path>... [--brief ui-brief.md] [--json]

A finding ruled on and kept is silenced from the file itself:
    product-ui: ignore PF1 <reason>        the line before, or the same line
    product-ui: ignore-file PF2 <reason>   anywhere in the file
A form with no reason is reported as PF0 and silences nothing.

Exit codes: 0 = PASS (no errors; warnings are allowed), 1 = FAIL (one or more errors),
2 = no file in scope.
"""

import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "profiles"))
sys.path.insert(0, HERE)
import check_pattern  # noqa: E402
import conventions  # noqa: E402
from profile_checks import check_file, files_in, read_conventions  # noqa: E402


def run(paths, brief_path=None):
    """(report, the brief read, why its conventions are unread, the files checked) for the paths of one screen."""
    files = files_in(paths)
    brief = check_pattern.find_brief(paths, brief_path)
    table, unread = read_conventions(brief)
    rep = check_pattern.Report()
    if table and files:
        hard = "ERROR"
        shown = table.get("keys.display") != "none"
        state = {
            "keys": (
                conventions.parse_keys(table.get("keys.function")) if shown else []
            )
            + conventions.parse_keys(table.get("keys.shortcuts")),
            "seen_keys": set(),
            "registers": False,
            "confirms": [],
            "entry": False,
            "screen_guard": False,
            "ignored": set(),
            "keys_unread": False,
        }
        for path in files:
            with open(path, encoding="utf-8", errors="replace") as handle:
                check_file(path, handle.read(), table, state, rep, hard)

        def whole(cid, message):
            """A finding on the screen as a whole, which `ignore-file` in any of its files silences."""
            if cid not in state["ignored"]:
                rep.add(hard, cid, brief, 0, message)

        # The registering key on a screen that holds an entry form. A key whose operation the screen lacks is left out of the build.
        for key, label, action in state["keys"]:
            if (
                action == "register"
                and state["entry"]
                and key not in state["seen_keys"]
                and not state["keys_unread"]
            ):
                whole(
                    "PF2",
                    f"the Conventions section gives `{key}` 「{label}」 ({action}), and no control carries it (data-key)",
                )
        if (
            table.get("waiting.block") == "screen"
            and state["registers"]
            and not state["screen_guard"]
        ):
            whole(
                "PF7",
                "the Conventions section blocks the screen while a registration runs (waiting.block screen), "
                'and no element carries data-guard="screen"',
            )
        confirm = table.get("confirm.register")
        if confirm == "always" and state["registers"] and not state["confirms"]:
            whole(
                "PF3",
                "the Conventions section asks before a registration (confirm.register always), and no dialog "
                'carries data-confirm="register"; build it from the feedback.confirm skeleton',
            )
        elif confirm == "never":
            for path, line in state["confirms"]:
                rep.add(
                    hard,
                    "PF3",
                    path,
                    line,
                    "a dialog asks before the registration, and the Conventions section gives confirm.register never",
                )
    return rep, brief, unread, files


def main():
    parser = argparse.ArgumentParser(
        description="Check that a built screen follows the conventions of its brief."
    )
    parser.add_argument("paths", nargs="+")
    parser.add_argument("--brief", help="path to ui-brief.md")
    parser.add_argument(
        "--json", action="store_true", help="emit machine-readable output"
    )
    args = parser.parse_args()

    rep, brief, unread, files = run(args.paths, args.brief)
    if not files:
        print("No file in scope.", file=sys.stderr)
        return 2
    status = "FAIL" if rep.errors else "PASS"
    if args.json:
        print(
            json.dumps(
                {
                    "status": status,
                    "brief": brief,
                    "conventions_unread": unread,
                    "files_checked": len(files),
                    "error_count": len(rep.errors),
                    "warning_count": len(rep.warnings),
                    "findings": rep.findings,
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
            f"{status}: {len(files)} file(s), {len(rep.errors)} error(s), {len(rep.warnings)} warning(s)"
            + (f"; {unread}, the checks were skipped" if unread else "")
        )
    return 1 if rep.errors else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(
        encoding="utf-8"
    )  # a cp932 or cp1252 console cannot print Japanese
    sys.stderr.reconfigure(encoding="utf-8")
    sys.exit(main())
