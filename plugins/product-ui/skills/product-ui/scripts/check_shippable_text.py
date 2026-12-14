#!/usr/bin/env python3
"""Deterministic (non-LLM) checks on whether a string should exist.

Standard library only. Runs checks ST1-ST10 against the files an implementation step
produced. The source of record for these checks is references/ban-list.md; change
that file first when a check or a threshold changes.

Errors mean a pattern settles it: the string describes the interface, describes the
layout, or is filler. Warnings mark tendencies, which is all the evidence behind
them supports.

Wording is out of scope. Whether a string that has earned its place is worded well
belongs to product-ui's check_copy.py.

CLI:
    python check_shippable_text.py <path>... [--surface lp|saas|desktop] [--css <file.css>]...
                                             [--checks ST7,ST10] [--dom <dump.json>] [--json]

Each <path> may be a file or a directory. The surface comes from meta.surface in the
nearest tokens.json (looked up from the first path) unless --surface overrides it. --css adds a stylesheet to the
cascade ST7 resolves against. --checks limits the run to the named check IDs.
--dom runs ST7 over a cdp.js dump, and the dump is then the only input.

Exit codes: 0 = PASS (no errors; warnings are allowed), 1 = FAIL (one or more errors),
2 = no path given holds a file in scope.
"""

import argparse
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent / "render"))
from shippable_checks import (  # noqa: E402
    check_declared_sizes,
    check_dump,
    check_file,
    check_script,
)
from shippable_css import find_theme, script_segments  # noqa: E402
from shippable_patterns import SCRIPT_SUFFIXES, STYLESHEET_SUFFIXES  # noqa: E402
from shippable_text import Report, collect_files, surface_of  # noqa: E402

# --- ST1: the screen describing itself -----------------------------------


# --- ST2: an instruction that points at the layout ------------------------


# --- ST3: the capability explainer ----------------------------------------


# --- ST4: helper text restating its label ---------------------------------


# --- ST5: a legend for the self-evident -----------------------------------


# --- ST6: inline tutorial prose -------------------------------------------


# --- ST7 / ST10: the size a run actually gets ------------------------------


# --- ST8: placeholder filler ----------------------------------------------


# --- ST9: a note defending the method ------------------------------------


# --- extraction -----------------------------------------------------------


# --- ST7 / ST10: sizes -----------------------------------------------------


# --- checks ---------------------------------------------------------------


def run(target, surface=None, extra_css=(), checks=None, dump=None):
    """target is a path or a list of paths; tokens.json and the theme are looked up from the first."""
    rep = Report(checks)
    if dump:
        check_dump(dump, rep)
        return rep, [Path(dump)]
    targets = [target] if isinstance(target, (str, os.PathLike)) else list(target)
    files = []
    for one in targets:
        files += [path for path in collect_files(one) if path not in files]
    surface = surface or surface_of(targets[0])
    theme = find_theme(targets[0])
    extra_css = [Path(one) for one in extra_css]
    read = []
    for path in files:
        raw = path.read_text(encoding="utf-8", errors="replace")
        suffix = path.suffix.lower()
        if suffix in STYLESHEET_SUFFIXES:
            check_declared_sizes(path, raw, rep)
        elif suffix in SCRIPT_SUFFIXES or suffix == ".json":
            # A script file with no user-visible string is no file to judge.
            segs = script_segments(raw, path)
            if not segs:
                continue
            check_script(path, raw, rep, surface, segs)
        else:
            check_file(path, raw, rep, surface, theme, extra_css)
        read.append(path)
    return rep, read


def main():
    parser = argparse.ArgumentParser(
        description="Run shippable-text existence checks ST1-ST10."
    )
    parser.add_argument(
        "paths", nargs="*", metavar="path", help="files or directories to check"
    )
    parser.add_argument(
        "--surface",
        choices=["lp", "saas", "desktop"],
        help="override meta.surface from tokens.json",
    )
    parser.add_argument(
        "--css",
        action="append",
        default=[],
        metavar="FILE.CSS",
        help="add a stylesheet to the cascade ST7 resolves against",
    )
    parser.add_argument(
        "--checks",
        metavar="ID,ID",
        help="run only these check IDs; any other ID is skipped",
    )
    parser.add_argument(
        "--dom",
        nargs="?",
        const=True,
        metavar="DUMP.JSON",
        help="run ST7 over a cdp.js dump as the only input",
    )
    parser.add_argument(
        "--json", action="store_true", help="emit machine-readable output"
    )
    args = parser.parse_args()

    dump = (
        args.dom
        if isinstance(args.dom, str)
        else (args.paths[0] if args.dom and args.paths else None)
    )
    targets = [dump] if dump else args.paths
    if not targets:
        parser.error("a path is required")
    for target in targets:
        if not Path(target).exists():
            print(f"FAIL: no such path: {target}", file=sys.stderr)
            return 1

    checks = (
        {one.strip().upper() for one in args.checks.split(",")} if args.checks else None
    )
    rep, files = run(targets, args.surface, args.css, checks, dump)

    # A directory that collected nothing is a wrong path or a wrong scope, and fails.
    if not files and any(Path(target).is_dir() for target in targets):
        print(f"FAIL: no files in scope: {', '.join(targets)}", file=sys.stderr)
        return 2
    status = "FAIL" if rep.errors else "PASS"

    if args.json:
        print(
            json.dumps(
                {
                    "status": status,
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
                f"{item['severity']:<5} [{item['id']}] {item['file']}:{item['line']}: "
                f"{item['message']}"
            )
            print(f"      {item['text']!r} -> {item['fix']}")
        print(
            f"{status}: {len(rep.errors)} error(s), {len(rep.warnings)} warning(s) "
            f"across {len(files)} file(s)"
        )

    return 1 if rep.errors else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(
        encoding="utf-8"
    )  # a cp932 or cp1252 console cannot print Japanese
    sys.stderr.reconfigure(encoding="utf-8")
    sys.exit(main())
