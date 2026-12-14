"""Writing a skeleton tree as shadcn/ui or HTML, and reading the project's tokens and components."""

import argparse
import json
import os
import re

import kit
import library
from scaffold_forms import attr_html, attr_jsx
from scaffold_tree import UI_IMPORT, Cond, Expr, Field, Loop, Note, Text, empty_state


def emit_text(node, stack, depth, uses, key):
    return ["  " * depth + node.text]


def emit_field(node, stack, depth, uses, key):
    return [
        "  " * depth
        + (
            f'{{String(item["{node.label}"] ?? "")}}'
            if stack == "shadcn"
            else f"{{{{{node.label}}}}}"
        )
    ]


def emit_note(node, stack, depth, uses, key):
    return [
        "  " * depth
        + (f"{{/* {node.text} */}}" if stack == "shadcn" else f"<!-- {node.text} -->")
    ]


def emit_loop(node, stack, depth, uses, key):
    pad = "  " * depth
    if stack == "shadcn":
        return (
            [pad + "{items.map((item, i) => ("]
            + emit(node.child, stack, depth + 1, uses, key=True)
            + [pad + "))}"]
        )
    return [pad + "<!-- one per item -->"] + emit(node.child, stack, depth, uses)


def emit_cond(node, stack, depth, uses, key):
    pad = "  " * depth
    if stack == "shadcn":
        return (
            [pad + "{items.length === 0 ? ("]
            + emit(node.empty, stack, depth + 1, uses)
            + [pad + ") : ("]
            + emit(node.filled, stack, depth + 1, uses)
            + [pad + ")}"]
        )
    return (
        [pad + "<!-- when the collection is empty, in place of the table: -->"]
        + emit(node.empty, stack, depth, uses)
        + [pad + "<!-- otherwise: -->"]
        + emit(node.filled, stack, depth, uses)
    )


def emit(node, stack, depth, uses, key=False):
    # An El, or any other class a skeleton holds, is written as an element.
    return EMITTERS.get(type(node), emit_element)(node, stack, depth, uses, key)


def emit_element(node, stack, depth, uses, key):
    pad = "  " * depth
    tag = node.tag if stack == "shadcn" else node.html
    if stack == "shadcn" and tag in UI_IMPORT:
        uses.add(tag)
    attrs = [("key", Expr("i", ""))] if key else []
    attrs += node.attrs
    rendered = " ".join(
        (attr_jsx if stack == "shadcn" else attr_html)(n, v)
        for n, v in attrs
        if not (stack == "html" and n in ("key", "variant"))
    )
    open_tag = f"<{tag}{' ' + rendered if rendered else ''}>"
    inline = [c for c in node.children if isinstance(c, (Text, Field))]
    if not node.children:
        return [pad + open_tag + f"</{tag}>"]
    if len(node.children) == 1 and inline:
        return [
            pad + open_tag + emit(node.children[0], stack, 0, uses)[0] + f"</{tag}>"
        ]
    out = [pad + open_tag]
    for child in node.children:
        out += emit(child, stack, depth + 1, uses)
    return out + [pad + f"</{tag}>"]


EMITTERS = {
    Text: emit_text,
    Field: emit_field,
    Note: emit_note,
    Loop: emit_loop,
    Cond: emit_cond,
}


def component_name(n, pid):
    return f"S{n}" + "".join(part.capitalize() for part in re.split(r"[.-]", pid))


def render_shadcn(n, result, pattern, root, needs_items):
    uses = set()
    body = emit(root, "shadcn", 2, uses)
    name = component_name(n, pattern["id"])
    head = [
        f"// product-ui scaffold: {pattern['id']} for section {result['section']} ({result['screen']}).",
        f"// Slots, their order and their limits: patterns/{pattern['id']}.json and the Slots table in ui-brief.md.",
        '// Replace each item["…"] with the record\'s own key, fill the notes, and keep every data-pattern attribute.',
    ]
    imports = {}
    for comp in sorted(uses):
        imports.setdefault(UI_IMPORT[comp], []).append(comp)
    head += [
        f'import {{ {", ".join(names)} }} from "@/components/ui/{mod}"'
        for mod, names in sorted(imports.items())
    ]
    fields = any(isinstance(c, Field) for c in walk(root))
    head += (
        ["", "type Item = Record<string, unknown>", ""]
        if needs_items or fields
        else [""]
    )
    if needs_items:
        sig = f"export function {name}({{ items, href }}: {{ items: Item[]; href: (item: Item) => string }}) {{"
        if not any("href(item)" in line for line in body):
            sig = f"export function {name}({{ items }}: {{ items: Item[] }}) {{"
        if (
            any(isinstance(c, Cond) for c in walk(root))
            or pattern["id"] == "record.activity"
        ):
            empty = []  # the table shows its own empty state; a record's history holds its creation at least
        else:
            empty = (
                ["  if (items.length === 0) {", "    return ("]
                + emit(empty_state(result["object"]), "shadcn", 3, uses)
                + ["    )", "  }"]
            )
        imports_used = []
    else:
        sig = (
            f"export function {name}({{ item }}: {{ item: Item }}) {{"
            if fields
            else f"export function {name}() {{"
        )
        empty = []
        imports_used = []
    del imports_used
    return "\n".join(head + [sig] + empty + ["  return ("] + body + ["  )", "}", ""])


def walk(node):
    yield node
    if isinstance(node, Cond):
        children = [node.empty, node.filled]
    else:
        children = getattr(node, "children", []) or (
            [node.child] if isinstance(node, Loop) else []
        )
    for child in children:
        yield from walk(child)


def render_html(result, pattern, root, needs_items):
    lines = [
        f"<!-- product-ui scaffold: {pattern['id']} for section {result['section']} ({result['screen']}).",
        f"     Slots, their order and their limits: patterns/{pattern['id']}.json and the Slots table in ui-brief.md.",
        "     Replace each {{label}} with the record's value, fill the notes, and keep every data-pattern attribute. -->",
    ]
    if (
        needs_items
        and not any(isinstance(c, Cond) for c in walk(root))
        and pattern["id"] != "record.activity"
    ):
        lines += [
            "<!-- when the collection is empty, in place of the list: -->"
        ] + emit(empty_state(result["object"]), "html", 0, set())
    return "\n".join(lines + emit(root, "html", 0, set()) + [""])


def render_note(stack, result, pattern):
    comp = (pattern.get("maps_to") or {}).get(stack)
    lines = [
        f"# {result['section']} ({result['screen']}): {pattern['id']}",
        "",
        f"Component: {comp or 'none in the preset; build it from the preset primitives'}.",
        f'Put `data-pattern="{pattern["id"]}"` on '
        + ("each item." if pattern["kind"] in library.ITEM_KINDS else "the block."),
        "",
        "| Slot | Shows | Attributes |",
        "|---|---|---|",
    ]
    for sid, shows, _ in result["slots"]:
        field = (
            f' data-pattern-field="{shows}"'
            if not shows.startswith("(") and not shows.startswith("the label")
            else ""
        )
        lines.append(f'| {sid} | {shows} | `data-pattern-slot="{sid}"{field}` |')
    return "\n".join(lines + [""])


def read_tokens(brief):
    """The tokens.json beside a brief as a dict; None where it is missing or does not parse."""
    path = os.path.join(os.path.dirname(os.path.abspath(brief)), "tokens.json")
    try:
        with open(path, encoding="utf-8") as handle:
            return json.load(handle)
    except (OSError, ValueError):
        return None


UI_IMPORT_LINE = re.compile(r'from "@/components/ui/([\w-]+)"')


def missing_ui(brief, files):
    """The shadcn/ui components the written skeletons import that the project lacks, in name order.

    The project is the nearest folder at or above the brief with a package.json; without one every imported
    component counts as missing.
    """
    used = sorted(
        {
            name
            for path in files
            for name in UI_IMPORT_LINE.findall(open(path, encoding="utf-8").read())
        }
    )
    project = os.path.dirname(os.path.abspath(brief))
    while not os.path.exists(os.path.join(project, "package.json")):
        parent = os.path.dirname(project)
        if parent == project:
            return used
        project = parent
    root = (
        os.path.join(project, "src", "renderer", "src")
        if kit.is_electron_vite(project)
        else (
            os.path.join(project, "src")
            if os.path.isdir(os.path.join(project, "src"))
            else project
        )
    )
    return [
        name
        for name in used
        if not os.path.exists(os.path.join(root, "components", "ui", name + ".tsx"))
    ]


def stack_from_tokens(brief):
    tokens = read_tokens(brief)
    if tokens is None:
        return "shadcn"
    meta = tokens.get("meta") or {}
    stack = meta.get("stack") or {}
    if stack.get("base") == "smarthr-ui":
        return "smarthr"
    if stack.get("base") == "astryx":
        return "astryx"
    if meta.get("reference") == "digital-agency-design-system":
        return "dads"
    if stack.get("renderer") in ("html", "server-templates"):
        return "html"
    return "shadcn"


def parse_args():
    """Parse the command line."""
    parser = argparse.ArgumentParser(
        description="Write the skeleton of each resolved section of ui-brief.md."
    )
    parser.add_argument("brief", help="path to ui-brief.md")
    parser.add_argument("--stack", choices=library.STACKS)
    parser.add_argument("--out")
    parser.add_argument(
        "--json", action="store_true", help="emit machine-readable output"
    )
    args = parser.parse_args()
    return args
