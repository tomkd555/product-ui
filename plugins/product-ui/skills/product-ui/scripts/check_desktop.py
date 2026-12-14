#!/usr/bin/env python3
"""product-ui: deterministic (non-LLM) checks of an Electron desktop window's source against its brief.

Standard library only. Reads the main process (src/main), the preload script (src/preload) and the renderer
(src/renderer/src) of a project, the command table (the command-set.ts the renderer holds, else
scaffold/command-set.ts), and the `## Window` and `## Command set` sections of the ui-brief.md beside the nearest tokens.json.
The source of record for these rules is references/desktop.md; change that file first when a check changes.

DK1 a BrowserWindow whose webPreferences sets contextIsolation false, sandbox false, nodeIntegration true or
    webSecurity false
DK2 the titleBarOverlay height differs from the title row, or minWidth and minHeight differ from `minimum`
DK3 no element of the title row carries app-region: drag, or a control inside it lacks no-drag
DK4 a call of globalShortcut.register
DK5 a command of `## Command set` missing from the command table, or one whose word, tab, group or keys differ
DK6 two commands with one key, or a Ctrl+Alt combination
DK7 no handler of the window's close event that waits for the renderer, or no data-confirm="close" in the renderer
DK8 Electron's default menu left in place (no Menu.setApplicationMenu), or optimizer.watchWindowShortcuts called

The checks read literal code with regular expressions: a value written as an expression is passed over.
DK1 to DK8 are errors, and DK0 (an ignore without a reason) is a warning. A project whose tokens.json is not on `desktop` gives no finding; with no tokens.json
the checks that need no brief run.

CLI:
    python check_desktop.py <project-dir> [--brief ui-brief.md] [--json]

A finding ruled on and kept is silenced from the file itself:
    product-ui: ignore DK2 <reason>        the line before, or the same line
    product-ui: ignore-file DK4 <reason>   anywhere in the file
A form with no reason is reported as DK0 and silences nothing.

Exit codes: 0 = PASS (no finding), 1 = FAIL (one or more findings), 2 = no file in scope.
"""

import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "patterns"))
sys.path.insert(0, HERE)
import check_pattern  # noqa: E402
from desktop_checks import (  # noqa: E402
    check_dk2,
    check_dk3,
    check_dk4,
    check_dk5,
    check_dk6,
    check_dk7,
    check_dk8,
)
from desktop_sources import (  # noqa: E402
    CODE_EXT,
    RENDERER_EXT,
    Scan,
    check_dk1,
    find_tokens,
    read_command_set,
    read_lines,
    read_table_file,
    read_window,
    source_files,
    surface_of,
)


def run(project, brief_path=None):
    """(report, the brief read, why no check ran or None, the files checked) for a project directory."""
    root = os.path.abspath(project)
    main = source_files(root, "src/main", CODE_EXT)
    preload = source_files(root, "src/preload", CODE_EXT)
    renderer = source_files(root, "src/renderer/src", RENDERER_EXT)
    files = main + preload + renderer
    rep = check_pattern.Report()
    tokens = find_tokens(root)
    brief = (
        brief_path
        if brief_path and os.path.isfile(brief_path)
        else (
            os.path.join(os.path.dirname(tokens), "ui-brief.md")
            if tokens
            and os.path.isfile(os.path.join(os.path.dirname(tokens), "ui-brief.md"))
            else None
        )
    )
    if not files:
        return rep, brief, None, files
    if tokens and surface_of(tokens) != "desktop":
        return rep, brief, "tokens.json is not on desktop", files
    scan = Scan(rep)
    for path in files:
        scan.load(path)
    lines = read_lines(brief)
    window = read_window(lines)
    expected = read_command_set(lines)
    # The table the application runs is the renderer's copy; scaffold/ holds what scaffold.py wrote from the brief.
    table_path = next(
        (p for p in renderer if os.path.basename(p) == "command-set.ts"), None
    )
    table_path = table_path or next(
        (
            p
            for p in (
                os.path.join(root, "scaffold", "command-set.ts"),
                os.path.join(os.path.dirname(brief), "scaffold", "command-set.ts")
                if brief
                else None,
            )
            if p and os.path.isfile(p)
        ),
        None,
    )
    table = read_table_file(table_path) if table_path else None
    check_dk1(scan, main)
    specs = [
        p
        for p in source_files(root, "src", CODE_EXT)
        + source_files(root, "scaffold", CODE_EXT)
        if os.path.basename(p) == "window-spec.ts"
    ]
    for path in specs:
        if path not in files:
            scan.load(path)
    check_dk2(scan, main, window, specs)
    check_dk3(scan, renderer)
    check_dk4(scan, files)
    check_dk5(scan, rep, brief, expected, table, table_path)
    check_dk6(
        scan, table if table is not None else (expected or []), table_path or brief
    )
    check_dk7(scan, main, renderer, root)
    check_dk8(scan, main, files)
    return rep, brief, None, files


def main():
    parser = argparse.ArgumentParser(
        description="Check an Electron desktop window's source against the brief of the desktop surface."
    )
    parser.add_argument(
        "project",
        help="project directory holding src/main, src/preload and src/renderer/src",
    )
    parser.add_argument("--brief", help="path to ui-brief.md")
    parser.add_argument(
        "--json", action="store_true", help="emit machine-readable output"
    )
    args = parser.parse_args()

    rep, brief, skipped, files = run(args.project, args.brief)
    if not files:
        print("No file in scope.", file=sys.stderr)
        return 2
    status = "FAIL" if rep.findings else "PASS"
    if args.json:
        print(
            json.dumps(
                {
                    "status": status,
                    "brief": brief,
                    "skipped": skipped,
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
            + (f"; {skipped}, the checks were skipped" if skipped else "")
        )
    return 1 if rep.findings else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(
        encoding="utf-8"
    )  # a cp932 or cp1252 console cannot print Japanese
    sys.stderr.reconfigure(encoding="utf-8")
    sys.exit(main())
