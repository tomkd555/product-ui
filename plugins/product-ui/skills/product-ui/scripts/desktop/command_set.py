"""product-ui: the desktop window's sections of ui-brief.md, read by patterns/resolve.py and patterns/scaffold.py.

Standard library only. On `meta.surface: desktop` the brief carries `## Window`, `## Commands` and `## File view`
(written at Step 3); `apply` fills the rows of `## Window` that the brief leaves out, adds the rows of the fixed
regions and writes `## Command set` after `## Conventions`. The same brief and the same profile give the same
section on every run. `command_set_ts` and `window_spec_ts` print the two files scaffold.py writes from it. The
source of record is references/desktop.md; change that file first when a rule changes.
"""

import json
import os
import sys

sys.path.insert(
    0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "profiles")
)
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import colour  # noqa: E402
from command_brief import (  # noqa: E402
    LATIN,
    SECTION_TITLE,
    TAB_TIPS,
    CommandSetError,
    cell,
    find_section,
    read_commands,
)
from command_rows import (  # noqa: E402
    build,
    command_set_lines,
    free_tip,
    read_command_set,
)
from window_panes import parse_window, window_rows  # noqa: E402

# ---------------------------------------------------------------- the brief's desktop sections


# ---------------------------------------------------------------- the profile


# ---------------------------------------------------------------- key tips


def tab_keytips(tabs):
    """{tab: key tip}: Office's letters for its own tabs, else the first free letter of the tab's name, then A to Z."""
    out, used = {}, ["F"]
    for tab in tabs:
        if tab in TAB_TIPS:
            out[tab] = TAB_TIPS[tab]
            used.append(TAB_TIPS[tab])
    for tab in tabs:
        if tab not in out:
            letters = [c for c in tab.upper() if c in LATIN]
            out[tab] = free_tip(letters + list(LATIN), used, f"the tab `{tab}`")
            used.append(out[tab])
    return out


# ---------------------------------------------------------------- building the command set


# ---------------------------------------------------------------- the window


def apply(lines, conv):
    """The brief with `## Window` completed and `## Command set` written after `## Conventions`."""
    rows = build(lines, conv)
    window = window_rows(lines, conv.get("name"), "zoom" in read_commands(lines)[1])
    parse_window(window)
    start, end = find_section(lines, "Window")
    body = lines[start:end]
    first = next(
        (i for i, line in enumerate(body) if line.strip().startswith("|")), None
    )
    table = ["| Item | Value |", "|---|---|"] + [
        f"| {item} | {cell(value)} |" for item, value in window
    ]
    if first is None:
        body = body[:1] + [""] + table + [""]
    else:
        last = first
        while last < len(body) and body[last].strip().startswith("|"):
            last += 1
        body = body[:first] + table + body[last:]
    lines = lines[:start] + body + lines[end:]
    section = command_set_lines(rows)
    found = find_section(lines, SECTION_TITLE)
    if found:
        return lines[: found[0]] + section + lines[found[1] :]
    conv_section = find_section(lines, "Conventions")
    at = conv_section[1] if conv_section else len(lines)
    return lines[:at] + section + lines[at:]


# ---------------------------------------------------------------- the files scaffold.py writes


def command_set_ts(lines):
    """`scaffold/command-set.ts`: one object per line, in the order of `## Command set`."""
    out = [
        "// Written by scripts/patterns/scaffold.py from the ## Command set section of ui-brief.md; change the brief and run it again.",
        'import type { CommandSpec } from "@/lib/commands"',
        "",
        "export const COMMAND_SET: CommandSpec[] = [",
    ]
    for r in read_command_set(lines):
        fields = [
            ("id", r["id"]),
            ("place", r["place"]),
            ("tab", r["tab"]),
            ("group", r["group"]),
            ("label", r["label"]),
            ("size", r["size"]),
            ("action", r["action"]),
            ("keys", r["keys"]),
            ("keytip", r["keytip"]),
            ("enabledWhen", r["enabled"]),
        ]
        out.append(
            "  { "
            + ", ".join(f"{k}: {json.dumps(v, ensure_ascii=False)}" for k, v in fields)
            + " },"
        )
    return "\n".join(out + ["]", ""])


def title_colors(tokens):
    """(colors, darkColors) of the title row in hex: `muted` for the ground, `foreground` for the symbols.

    `darkColors` is None where tokens.json declares no `color_dark`; a key the dark theme leaves out takes the light value.
    """
    light = (tokens or {}).get("color") or {}
    dark = (tokens or {}).get("color_dark")

    def pick(theme, fallback):
        out = {}
        for key, name in (("background", "muted"), ("symbol", "foreground")):
            value = theme.get(name) or fallback.get(name)
            hexed = colour.oklch_to_hex(value) if value else None
            if hexed is None:
                raise CommandSetError(
                    f"tokens.json: `{name}` is not an oklch(...) colour, which the title row's caption buttons need in hex"
                )
            out[key] = hexed
        return out

    return pick(light, {}), (pick(dark, light) if dark else None)


def window_spec(lines, values, tokens=None):
    """`WINDOW_SPEC` as a dict: the window, the title row's colours, the tabs with their key tips, the collapse order and the save prompt."""
    spec = parse_window(window_rows(lines, None, False))
    spec["colors"], dark = title_colors(tokens)
    if dark:
        spec["darkColors"] = dark
    set_rows = read_command_set(lines)
    tabs = []
    for r in set_rows:
        if r["place"] == "ribbon" and r["tab"] not in tabs:
            tabs.append(r["tab"])
    tips = tab_keytips(tabs)
    spec["tabs"] = [{"name": t, "keytip": tips[t]} for t in tabs]
    spec["collapse"] = read_commands(lines)[2]
    buttons = values.get("confirm.close_buttons")
    sentence = values.get("confirm.close_sentence")
    if not sentence or not buttons or len(buttons) != 3:
        raise CommandSetError(
            "the profile gives no save prompt: set confirm.close_sentence and confirm.close_buttons (three words)"
        )
    spec["closePrompt"] = {"sentence": sentence, "buttons": list(buttons)}
    return spec


def window_spec_ts(lines, values, tokens=None):
    """`scaffold/window-spec.ts`: `WINDOW_SPEC`, read by the kit's main process and renderer."""
    body = json.dumps(window_spec(lines, values, tokens), ensure_ascii=False, indent=2)
    return (
        "// Written by scripts/patterns/scaffold.py from the ## Window section of ui-brief.md; change the brief and run it again.\n"
        'import type { WindowSpec } from "./window-types"\n\n'
        f"export const WINDOW_SPEC: WindowSpec = {body}\n"
    )
