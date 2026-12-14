"""The checks DK2 to DK8."""

import os
import re

import markup_scan
from desktop_sources import (
    APPLICATION_MENU,
    CLOSE_HANDLER,
    CONFIRM_CLOSE,
    CONTROL_TAGS,
    DRAG,
    GLOBAL_SHORTCUT,
    KEY_SPLIT,
    NO_DRAG,
    ROLE_BUTTON,
    TITLE_ROW,
    WATCH_SHORTCUTS,
    block_at,
    key_parts,
    normal_cell,
    normal_keys,
    object_after,
)


def check_dk2(scan, main, window, specs=()):
    # The kit's main process reads both values from WINDOW_SPEC, which scaffold.py writes into window-spec.ts.
    for path in specs:
        code = scan.code[path]
        row = re.search(r'"titleRow"\s*:\s*(\d+)', code)
        if row and int(row.group(1)) != window["title_row"]:
            scan.report(
                "DK2",
                path,
                row.start(),
                f"WINDOW_SPEC gives the title row {row.group(1)}px, and ## Window gives {window['title_row']}px",
            )
        minimum = re.search(
            r'"minimum"\s*:\s*\{\s*"width"\s*:\s*(\d+)\s*,\s*"height"\s*:\s*(\d+)', code
        )
        if (
            minimum
            and window["minimum"]
            and (int(minimum.group(1)), int(minimum.group(2)))
            != tuple(window["minimum"])
        ):
            scan.report(
                "DK2",
                path,
                minimum.start(),
                f"WINDOW_SPEC gives the minimum {minimum.group(1)}x{minimum.group(2)}, "
                f"and ## Window gives {window['minimum'][0]}x{window['minimum'][1]}",
            )
    for path in main:
        code = scan.code[path]
        for m in re.finditer(r"\btitleBarOverlay\s*:", code):
            span = object_after(code, m)
            height = (
                re.search(r"\bheight\s*:\s*(\d+)\b", code[span[0] : span[1]])
                if span
                else None
            )
            if height and int(height.group(1)) != window["title_row"]:
                scan.report(
                    "DK2",
                    path,
                    span[0] + height.start(),
                    f"the titleBarOverlay height is {height.group(1)}, and the title row is {window['title_row']}px",
                )
        if window["minimum"]:
            for name, wanted in zip(("minWidth", "minHeight"), window["minimum"]):
                for m in re.finditer(r"\b" + name + r"\s*:\s*(\d+)\b", code):
                    if int(m.group(1)) != wanted:
                        scan.report(
                            "DK2",
                            path,
                            m.start(),
                            f"{name} is {m.group(1)}, and `minimum` of ## Window gives {wanted}",
                        )


def check_dk3(scan, renderer):
    found_row, drag = False, False
    for path in renderer:
        code = scan.code[path]
        drag = drag or bool(DRAG.search(code))
        if os.path.splitext(path)[1].lower() == ".css":
            continue
        tags = [
            (m.start(), markup_scan.tag_end(code, m.start()), m.group("name"))
            for m in markup_scan.OPEN_TAG.finditer(code)
        ]
        for start, end_open, name in tags:
            if not TITLE_ROW.search(code, start, end_open):
                continue
            found_row = True
            end = markup_scan.element_end(code, name, start, end_open)
            inner = [t for t in tags if start < t[0] < end]
            for c_start, c_end, c_name in inner:
                if not (
                    c_name in CONTROL_TAGS or ROLE_BUTTON.search(code, c_start, c_end)
                ):
                    continue
                marked = NO_DRAG.search(code, c_start, c_end) or any(
                    a_start
                    < c_start
                    < markup_scan.element_end(code, a_name, a_start, a_end)
                    and NO_DRAG.search(code, a_start, a_end)
                    for a_start, a_end, a_name in inner
                )
                if not marked:
                    scan.report(
                        "DK3",
                        path,
                        c_start,
                        f"the control `<{c_name}>` in the title row lacks `app-region: no-drag`, so the drag region takes its clicks",
                    )
    if found_row and not drag:
        scan.report_whole(
            "DK3",
            os.path.dirname(renderer[0]),
            "no element of the title row carries `app-region: drag`, so the window cannot be moved by its title row",
        )
    elif renderer and not found_row:
        scan.report_whole(
            "DK3",
            os.path.dirname(renderer[0]),
            'no element with data-region="title-row" in the renderer',
        )


def check_dk4(scan, files):
    for path in files:
        for m in GLOBAL_SHORTCUT.finditer(scan.code[path]):
            scan.report(
                "DK4",
                path,
                m.start(),
                "globalShortcut takes the key while the application is out of focus; handle the key in the renderer's command table",
            )


def check_dk5(scan, rep, brief, expected, table, table_path):
    if expected is None:
        return
    if table is None:
        scan.report_whole(
            "DK5",
            brief,
            "the command table (scaffold/command-set.ts) is missing, and ## Command set holds %d command%s"
            % (len(expected), "" if len(expected) == 1 else "s"),
        )
        return
    have = {(row["id"], row["place"]): row for row in table}
    for row in expected:
        mine = have.get((row["id"], row["place"]))
        if mine is None:
            rep.add(
                "ERROR",
                "DK5",
                brief,
                row["line"],
                f"the command `{row['id']}` ({row['place']}) of ## Command set is missing from the command table",
            )
            continue
        diffs = [
            f"{name} 「{mine_value}」 against 「{want}」"
            for name, mine_value, want in (
                ("word", mine["label"], row["label"]),
                ("tab", normal_cell(mine["tab"]), normal_cell(row["tab"])),
                ("group", normal_cell(mine["group"]), normal_cell(row["group"])),
                ("keys", normal_keys(mine["keys"]), normal_keys(row["keys"])),
            )
            if mine_value != want
        ]
        if diffs:
            rep.add(
                "ERROR",
                "DK5",
                table_path,
                mine["line"],
                f"the command `{row['id']}` ({row['place']}) differs from ## Command set: "
                + ", ".join(diffs),
            )


def check_dk6(scan, rows, where):
    seen = {}
    for row in rows:
        if normal_keys(row["keys"]) == "none":
            continue
        for key in KEY_SPLIT.split(row["keys"]):
            mods, name = key_parts(key)
            if {"ctrl", "alt"} <= mods or {"control", "alt"} <= mods:
                scan.rep.add(
                    "ERROR",
                    "DK6",
                    where,
                    row["line"],
                    f"the command `{row['id']}` uses `{key}`; Windows reads AltGr as Ctrl+Alt, so the key types a character on many keyboards",
                )
            first = seen.setdefault((mods, name), row)
            if first["id"] != row["id"]:
                scan.rep.add(
                    "ERROR",
                    "DK6",
                    where,
                    row["line"],
                    f"`{key}` runs `{first['id']}` and `{row['id']}`",
                )


def handler_body(code, after):
    """The text of the close handler that starts at `after`: a function literal, or the function a name refers to; None when unread."""
    m = re.compile(
        r"\s*(?:async\s*)?(?:function\b[^{]*|\([^()]*\)\s*(?::\s*[\w<>\[\]]+\s*)?=>\s*|\w+\s*=>\s*)\{"
    ).match(code, after)
    if m:
        start, end = block_at(code, m.end() - 1)
        return code[start:end]
    name = re.compile(r"\s*(\w+)\s*[,)]").match(code, after)
    if name:
        d = re.search(
            r"(?:function\s+%s\b[^{]*|(?:const|let|var)\s+%s\s*=\s*(?:async\s*)?(?:function\b[^{]*|\([^()]*\)\s*=>\s*|\w+\s*=>\s*))\{"
            % (name.group(1), name.group(1)),
            code,
        )
        if d:
            start, end = block_at(code, d.end() - 1)
            return code[start:end]
    return None


def check_dk7(scan, main, renderer, where):
    if main:
        handlers = [
            (path, m) for path in main for m in CLOSE_HANDLER.finditer(scan.code[path])
        ]
        waits = False
        for path, m in handlers:
            body = handler_body(scan.code[path], m.end())
            if body is None or (
                "preventDefault" in body and re.search(r"\.send\s*\(", body)
            ):
                waits = True
        if not waits:
            if handlers:
                path, m = handlers[0]
                scan.report(
                    "DK7",
                    path,
                    m.start(),
                    "the close handler does not stop the event and send the renderer a close request, so a changed document closes unsaved",
                )
            else:
                scan.report_whole(
                    "DK7",
                    os.path.dirname(main[0]),
                    "no handler of the window's close event: a changed document closes without the save prompt",
                )
    if renderer and not any(CONFIRM_CLOSE.search(scan.code[path]) for path in renderer):
        scan.report_whole(
            "DK7",
            os.path.dirname(renderer[0]),
            'no element with data-confirm="close" in the renderer: no save prompt',
        )


def check_dk8(scan, main, files):
    if main and not any(APPLICATION_MENU.search(scan.code[path]) for path in main):
        scan.report_whole(
            "DK8",
            os.path.dirname(main[0]),
            "Menu.setApplicationMenu is never called, so Electron's default menu and its keys stay in place",
        )
    for path in files:
        for m in WATCH_SHORTCUTS.finditer(scan.code[path]):
            scan.report(
                "DK8",
                path,
                m.start(),
                "optimizer.watchWindowShortcuts binds F12 to DevTools, and F12 is 名前を付けて保存",
            )
