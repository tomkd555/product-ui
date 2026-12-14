#!/usr/bin/env python3
"""product-ui: deterministic (non-LLM) checks that each built container follows its pattern.

Standard library only. Reads the markup for the three attributes scaffold.py writes and the
build keeps: data-pattern on a pattern's item or block, data-pattern-slot on each slot, and
data-pattern-field on a slot that shows a property of the object. A slot belongs to the nearest
data-pattern element around it; an element carrying both attributes is a slot of the pattern
around it and the root of its own. The source of record for these rules is
references/patterns.md; change that file first when a check or a threshold changes.

PT1, PT2, PT4 and PT5 mean a container cannot be the pattern it names: a required slot is
missing, a limit is passed, the id is unknown or unplanned, a whole-item link holds another
control. They are warnings until the calibration in research/20261103-real-site-patterns
settles which become errors (decision D3 of its plan); --strict reports them as errors now.
PT3, PT6 and PT7 mean the screen departs from the plan: slots out of order, a field the
Slots table does not hold, a planned pattern with no element on the screen. The feedback patterns
the decision table attaches to an entry screen (feedback.confirm, feedback.message) pass PT2 on
any screen.

The brief is ui-brief.md beside the nearest tokens.json above the paths (up to three
directories), unless --brief names it. Without a brief, PT2's plan half, PT6 and PT7 are
skipped. The scaffold/ directory beside the brief is skipped: it is the input.

CLI:
    python check_pattern.py <path>... [--brief ui-brief.md] [--strict] [--json]

A finding ruled on and kept is silenced from the markup itself:
    product-ui: ignore PT3 <reason>        the line before, or the same line
    product-ui: ignore-file PT6 <reason>   anywhere in the file
A form with no reason is reported as PT0 and silences nothing.

Exit codes: 0 = PASS (no errors; warnings are allowed), 1 = FAIL (one or more errors),
2 = no file in scope.
"""

import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "patterns"))
import library  # noqa: E402
from pattern_checks import check_file  # noqa: E402
from pattern_scan import Report, Run, files_in, find_brief, read_plan  # noqa: E402


def main():
    parser = argparse.ArgumentParser(
        description="Check that each built container follows its pattern."
    )
    parser.add_argument("paths", nargs="+")
    parser.add_argument("--brief", help="path to ui-brief.md")
    parser.add_argument(
        "--strict", action="store_true", help="report PT1, PT2, PT4 and PT5 as errors"
    )
    parser.add_argument(
        "--json", action="store_true", help="emit machine-readable output"
    )
    args = parser.parse_args()

    files = files_in(args.paths)
    if not files:
        print("No markup file in scope.", file=sys.stderr)
        return 2
    patterns = library.load_library()
    brief = find_brief(args.paths, args.brief)
    planned, plan_fields, unread = read_plan(brief)
    rep = Report()
    run = Run(patterns, planned, plan_fields, rep, args.strict)
    used_ids, seen_fields = run.used_ids, run.seen_fields
    for path in files:
        with open(path, encoding="utf-8", errors="replace") as handle:
            text = handle.read()
        check_file(path, text, run)
    if planned is not None:
        for pid in sorted(planned - used_ids):
            rep.add(
                "WARN",
                "PT7",
                brief,
                0,
                f'the brief plans `{pid}`, and no element carries data-pattern="{pid}"; '
                "build the section from its skeleton",
            )
        for pid, wanted in sorted((plan_fields or {}).items()):
            missing = sorted(wanted - seen_fields.get(pid, set()))
            if pid in used_ids and missing and "*" not in seen_fields.get(pid, set()):
                rep.add(
                    "WARN",
                    "PT6",
                    brief,
                    0,
                    f"the Slots rows of `{pid}` assign {', '.join(missing)}, and no slot "
                    "shows it (data-pattern-field)",
                )
    status = "FAIL" if rep.errors else "PASS"
    if args.json:
        print(
            json.dumps(
                {
                    "status": status,
                    "brief": brief,
                    "plan_unread": unread,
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
            + (f"; {unread}, the plan checks were skipped" if unread else "")
        )
    return 1 if rep.errors else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(
        encoding="utf-8"
    )  # a cp932 or cp1252 console cannot print Japanese
    sys.stderr.reconfigure(encoding="utf-8")
    sys.exit(main())
