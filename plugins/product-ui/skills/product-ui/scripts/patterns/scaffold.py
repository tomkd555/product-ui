#!/usr/bin/env python3
"""product-ui: write the skeleton of each resolved section, deterministically.

Standard library only. Reads ui-brief.md through resolve.py (the brief must be up to date:
run resolve.py first), and writes one file per section that has a pattern, in the order the
brief lists them. Each skeleton holds the pattern's slots in the pattern's order, filled with
the properties the Slots table assigns, and marks them with the attributes check_pattern.py
and check_render.py read:

    data-pattern="<id>"          on the item (row, card, tile, badge) or the block (table, header)
    data-pattern-slot="<slot>"   on each slot
    data-pattern-field="<label>" on a slot that shows a property of the object

The build fills the data and the words and keeps the attributes. A slot is added or removed in
the brief first. The source of record is references/patterns.md.

The skeletons of the six patterns from business packages (entry.slip, master.form,
collection.conditions, action.function-keys, feedback.confirm, feedback.message) also carry the
conventions of the brief's Conventions section, read from the tokens.json beside the brief: the
keys, the words, the required mark, the confirmation sentence and the form and time of a message,
with the attributes references/profiles.md lists (data-enter, data-key, data-action, data-confirm,
data-message, data-guard). On `shadcn` they are written on the parts of the kit (scripts/kit.py).

Stacks: `shadcn` writes React (TSX) on the shadcn/ui components; `html` writes static HTML
with {{label}} placeholders; `dads`, `smarthr` and `astryx` write a Markdown note naming the
preset's component and the attributes each slot takes. Without --stack the stack comes from
tokens.json beside the brief: `stack.base` smarthr-ui gives smarthr, `stack.base` astryx gives
astryx, `meta.reference` digital-agency-design-system gives dads, `stack.renderer` html or
server-templates gives html, and anything else gives shadcn.

CLI:
    python scaffold.py <ui-brief.md> [--stack shadcn|html|dads|smarthr|astryx] [--out DIR] [--json]

--out defaults to `scaffold/` beside the brief. The same brief writes the same bytes.

Exit codes: 0 = written, 1 = the brief is out of date or a section cannot be resolved.
"""

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(
    0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "profiles")
)
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import brief_sections  # noqa: E402
import conventions  # noqa: E402
import library  # noqa: E402
import resolve  # noqa: E402
from scaffold_forms import (  # noqa: E402
    skeleton_conditions,
    skeleton_confirm,
    skeleton_function_keys,
    skeleton_master,
)
from scaffold_lines import (  # noqa: E402
    RESULT_PHRASE,
    build,
    head_lines,
    import_lines,
    js,
    word_of,
)
from scaffold_render import (  # noqa: E402
    component_name,
    missing_ui,
    parse_args,
    read_tokens,
    render_html,
    render_note,
    render_shadcn,
    stack_from_tokens,
)
from scaffold_slip import skeleton_slip  # noqa: E402
from scaffold_tree import command_set  # noqa: E402


def skeleton_message(name, result, pattern, fields, values, stack):
    kind, duration, most = (
        values["messages.result"],
        values["messages.duration_ms"],
        values["messages.max"],
    )
    until = duration == conventions.UNTIL_CLOSED
    stays = "until it is closed" if until else f"for {duration} ms"
    rule = f"{RESULT_PHRASE[kind]}" + (
        "" if kind == "new-entry" else f", {stays}, {most} at a time"
    )
    save = word_of(values, "save", "保存")
    example = f"{result['object'] or '{object}'}を{save}しました。"
    if stack == "html":
        out = head_lines(result, pattern, stack) + [
            f"<!-- the result of an operation: {rule} (Conventions, messages) -->"
        ]
        if kind != "new-entry":
            out += [
                f'<div data-pattern="{pattern["id"]}" data-message="result" data-message-kind="{kind}" data-duration="{duration}" role="status">',
                f'  <p data-pattern-slot="text">{example}</p>',
            ]
            if until:
                out.append(
                    f'  <button type="button" data-pattern-slot="close">{pattern["labels"]["close"]}</button>'
                )
            out.append("</div>")
        return "\n".join(out + [""])
    if kind == "status-bar":
        out = head_lines(result, pattern, stack) + import_lines(["ShellApi"])
        out += [
            "",
            "/**",
            f" * The messages of this screen: {rule} (Conventions, messages).",
            f" * After an operation ends, call `notify` of the shell's api: `notify({js(example)})`.",
            " */",
            f'export function {name}({{ notify }}: Pick<ShellApi, "notify">, text = {js(example)}) {{',
            "  notify(text)",
            "}",
        ]
        return "\n".join(out + [""])
    placed = kind in ("bar", "near-control")
    out = head_lines(result, pattern, stack) + import_lines(
        (["Messages"] if placed else []) + ["useMessages"]
    )
    out += [
        "",
        "/**",
        f" * The messages of this screen: {rule} (Conventions, messages).",
        f" * After an operation ends, call `show`: `show({js(example)})`; an operation that can be taken back passes `undo`.",
        " */",
        f"export function use{name}() {{",
        f'  return useMessages({{ result: "{kind}", durationMs: {"null" if until else duration}, max: {most} }})',
        "}",
    ]
    if placed:
        where = (
            "at the top of the content"
            if kind == "bar"
            else "beside the control that ran the operation"
        )
        out += [
            "",
            f"/** Place it {where}, with the `messages` and the `close` of the hook above. */",
            f'export function {name}({{ messages, onClose }}: {{ messages: ReturnType<typeof use{name}>["messages"]; onClose: (id: number) => void }}) {{',
            f'  return <Messages messages={{messages}} kind="{kind}" durationMs={{{"null" if until else duration}}} onClose={{onClose}} />',
            "}",
        ]
    return "\n".join(out + [""])


SKELETONS = {
    "entry.slip": skeleton_slip,
    "master.form": skeleton_master,
    "collection.conditions": skeleton_conditions,
    "action.function-keys": skeleton_function_keys,
    "feedback.confirm": skeleton_confirm,
    "feedback.message": skeleton_message,
}


def main():
    args = parse_args()
    try:
        with open(args.brief, encoding="utf-8") as handle:
            text = handle.read()
    except FileNotFoundError:
        print(f"FAIL: no such file: {args.brief}", file=sys.stderr)
        return 1
    patterns = library.load_library()
    try:
        conv = resolve.load_conventions(args.brief)
        new_lines, results = resolve.resolve(
            text.split("\n"), library.load_index(), patterns, conv
        )
    except resolve.Stop as exc:
        print(f"FAIL: {exc}")
        return 1
    if "\n".join(new_lines) != text:
        print("FAIL: the brief is out of date; run resolve.py first")
        return 1
    stack = args.stack or stack_from_tokens(args.brief)
    out_dir = args.out or os.path.join(
        os.path.dirname(os.path.abspath(args.brief)), "scaffold"
    )
    os.makedirs(out_dir, exist_ok=True)
    written = write_skeletons(stack, new_lines, results, patterns, conv, out_dir)
    if conv.get("surface") == "desktop":
        try:
            desktop_files = {
                "command-set.ts": command_set.command_set_ts(new_lines),
                "window-spec.ts": command_set.window_spec_ts(
                    new_lines, conv["values"], read_tokens(args.brief)
                ),
            }
        except command_set.CommandSetError as exc:
            print(f"FAIL: {exc}")
            return 1
        for name, body in desktop_files.items():
            path = os.path.join(out_dir, name)
            with open(path, "w", encoding="utf-8", newline="\n") as handle:
                handle.write(body)
            written.append(
                {
                    "section": "Command set"
                    if name.startswith("command")
                    else "Window",
                    "screen": "(window)",
                    "pattern": name,
                    "file": path,
                }
            )
    needed = (
        missing_ui(
            args.brief, [w["file"] for w in written if w["file"].endswith(".tsx")]
        )
        if stack == "shadcn"
        else []
    )
    if args.json:
        print(
            json.dumps(
                {
                    "status": "PASS",
                    "stack": stack,
                    "files": written,
                    "shadcn_add": needed,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
    else:
        for w in written:
            print(f"{w['screen']} / {w['section']}: {w['pattern']} -> {w['file']}")
        if needed:
            print(f"next: npx shadcn@latest add {' '.join(needed)}")
        print(f"PASS: {len(written)} file(s), stack {stack}")
    return 0


def write_skeletons(stack, new_lines, results, patterns, conv, out_dir):
    """Write the skeleton of each resolved section into out_dir; return what was written."""
    ext = {"shadcn": ".tsx", "html": ".html"}.get(stack, ".md")
    written = []
    n = 0
    # The section keys a conventions skeleton reads (lines, auto, required, groups), by screen and section.
    section_fields = {
        (b["screen"], s["name"]): s["fields"]
        for b in brief_sections.read_blocks(new_lines)
        for s in b["sections"]
    }
    for result in results:
        if not result["pattern"]:
            continue
        n += 1
        pattern = patterns[result["pattern"]]
        if stack in ("shadcn", "html") and pattern["id"] in SKELETONS:
            body = SKELETONS[pattern["id"]](
                component_name(n, pattern["id"]),
                result,
                pattern,
                section_fields.get((result["screen"], result["section"]), {}),
                conv["values"],
                stack,
            )
        elif stack in ("shadcn", "html"):
            root, needs_items = build(
                pattern, result["slots"], result["object"], result["section"]
            )
            body = (
                render_shadcn(n, result, pattern, root, needs_items)
                if stack == "shadcn"
                else render_html(result, pattern, root, needs_items)
            )
        else:
            body = render_note(stack, result, pattern)
        path = os.path.join(out_dir, f"{n:02d}-{pattern['id'].replace('.', '-')}{ext}")
        with open(path, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(body)
        written.append(
            {
                "section": result["section"],
                "screen": result["screen"],
                "pattern": pattern["id"],
                "file": path,
            }
        )
    return written


if __name__ == "__main__":
    sys.stdout.reconfigure(
        encoding="utf-8"
    )  # a cp932 or cp1252 console cannot print Japanese
    sys.stderr.reconfigure(encoding="utf-8")
    sys.exit(main())
