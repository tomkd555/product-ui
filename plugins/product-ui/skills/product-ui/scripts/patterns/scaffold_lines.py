"""The dispatch by pattern to the skeleton builders, and the lines the form skeletons share."""

import json

import conventions
from scaffold_skeletons import SKELETONS
from scaffold_tree import fields_of


def build(pattern, rows, obj, section=None):
    """The skeleton tree for one section: (root, needs_items). `section` is the section's name in the brief."""
    pid = pattern["id"]
    one = lambda s: (fields_of(rows, s) or [None])[0]  # noqa: E731
    labels = pattern.get("labels") or {}
    if pid not in SKELETONS:
        raise ValueError(f"no skeleton for {pid}")
    builder, names = SKELETONS[pid]
    values = {
        "pid": pid,
        "one": one,
        "rows": rows,
        "labels": labels,
        "obj": obj,
        "section": section,
    }
    return builder(*(values[name] for name in names))


CONVENTION_PATTERNS = (
    "entry.slip",
    "master.form",
    "collection.conditions",
    "action.function-keys",
    "feedback.confirm",
    "feedback.message",
)


KIT = {
    "FormField": "@/components/form-field",
    "LineGrid": "@/components/line-grid",
    "FunctionKey": "@/components/function-keys",
    "FunctionKeys": "@/components/function-keys",
    "ConfirmDialog": "@/components/confirm-dialog",
    "Messages": "@/components/message-bar",
    "useMessages": "@/components/message-bar",
    "Input": "@/components/ui/input",
    "Button": "@/components/ui/button",
    "TableCell": "@/components/ui/table",
    "useEnterKeys": "@/lib/keys",
    "useKeyButtons": "@/lib/keys",
    "useSubmitGuard": "@/lib/submit-guard",
    "useRef": "react",
    "ReactNode": "react",
    "ShellApi": "@/components/document-shell",
}


TYPE_ONLY = ("ReactNode", "ShellApi")


RESULT_PHRASE = {
    "toast": "a toast",
    "bar": "a bar at the top of the content",
    "near-control": "a line beside the control",
    "status-bar": "the window's status bar, through the shell's notify",
    "new-entry": "no message: the form empties and the focus returns to its first field",
}


def js(text):
    """A string as a JavaScript literal."""
    return json.dumps(text, ensure_ascii=False)


def word_of(values, operation, fallback):
    """The word the conventions give an operation; the fallback where the project settles it in voice.terms."""
    word = values.get(f"words.{operation}")
    return fallback if word in (None, conventions.VOICE_TERMS) else word


def screen_title(result):
    """The screen's name in the brief, which heads an entry screen: its heading up to the route."""
    return result["screen"].split(" `")[0].strip() or result["object"]


def number_lines(stack, pad, number):
    """The number of a slip, which the system assigns: shown as text beside the fields the reader enters."""
    if stack == "shadcn":
        return [
            f'{pad}<div data-pattern-slot="number" data-pattern-field="{number}" className="space-y-1">',
            f'{pad}  <p className="text-sm font-bold">{number}</p>',
            f'{pad}  <p className="tabular-nums">{{String(item[{js(number)}] ?? "")}}</p>',
            f"{pad}</div>",
            f"{pad}{{/* the system assigns the number; where the reader types it, make it a field of the header */}}",
        ]
    return [
        f'{pad}<div data-pattern-slot="number" data-pattern-field="{number}" class="space-y-1">',
        f'{pad}  <p class="text-sm font-bold">{number}</p>',
        f'{pad}  <p class="tabular-nums">{{{{{number}}}}}</p>',
        f"{pad}</div>",
        f"{pad}<!-- the system assigns the number; where the reader types it, make it a field of the header -->",
    ]


def register_words(values):
    """(the word of a registration on a new record, the word on an existing one); the two are equal in most families."""
    save = word_of(values, "save", "保存")
    return word_of(values, "create", save), save


def shortcut(values, action):
    """The shortcut of the conventions that runs an action, as {"keys", "label"}, or None."""
    return next(
        (k for k in values.get("keys.shortcuts") or [] if k["action"] == action), None
    )


def head_lines(result, pattern, stack):
    lines = [
        f"product-ui scaffold: {pattern['id']} for section {result['section']} ({result['screen']}).",
        f"Slots, their order and their limits: patterns/{pattern['id']}.json and the Slots table in ui-brief.md.",
        "The keys, the words, the required mark and the messages: the Conventions section of ui-brief.md.",
        "Bind the values, fill the notes, and keep every data- attribute.",
    ]
    if stack == "shadcn":
        return ["// " + line for line in lines]
    return (
        ["<!-- " + lines[0]]
        + ["     " + line for line in lines[1:-1]]
        + ["     " + lines[-1] + " -->"]
    )


def import_lines(names):
    """The import statements of a TSX skeleton for the kit parts and components it names."""
    modules = {}
    for name in names:
        modules.setdefault(KIT[name], []).append(name)
    out = []
    for module in sorted(modules, key=lambda m: (m != "react", m)):
        listed = ", ".join(
            ("type " + n) if n in TYPE_ONLY else n
            for n in sorted(modules[module], key=str.lower)
        )
        out.append(f'import {{ {listed} }} from "{module}"')
    return out


def field_jsx(
    pad,
    slot_name,
    label,
    required,
    mark,
    source="item",
    change="onField",
    field=True,
    errors=True,
):
    """One labelled field on the kit's FormField."""
    attrs = (
        [f'data-pattern-slot="{slot_name}"']
        + ([f'data-pattern-field="{label}"'] if field else [])
        + [f"label={js(label)}"]
    )
    if required:
        attrs += ["required", f'requiredMark="{mark}"']
    if errors:
        attrs.append(f"error={{errors[{js(label)}]}}")
    return [
        f"{pad}<FormField {' '.join(attrs)}>",
        f'{pad}  {{(control) => <Input {{...control}} name={js(label)} value={{String({source}[{js(label)}] ?? "")}} '
        f"onChange={{(event) => {change}({js(label)}, event.target.value)}} />}}",
        f"{pad}</FormField>",
    ]


def mark_html(mark):
    if mark == "asterisk":
        return ' <span data-required-mark="asterisk" class="text-destructive"><span aria-hidden="true">*</span><span class="sr-only">必須</span></span>'
    return ' <span data-required-mark="text" class="text-destructive">必須</span>'


def field_html(pad, slot_name, label, required, mark, field=True):
    attr = f' data-pattern-field="{label}"' if field else ""
    return [
        f'{pad}<div data-pattern-slot="{slot_name}"{attr} class="space-y-1.5">',
        f'{pad}  <label for="f-{label}" class="flex items-center gap-2 text-sm font-medium">{label}{mark_html(mark) if required else ""}</label>',
        f'{pad}  <input id="f-{label}" name="{label}" value="{{{{{label}}}}}"{" required" if required else ""}>',
        f"{pad}</div>",
    ]


def entry_hooks(values, name):
    """(imports, hook lines, form attributes, closing notes) that carry keys.enter and keys.enter_last into an entry form."""
    enter, last = values["keys.enter"], values["keys.enter_last"]
    if enter == "next-field":
        return (
            ["useRef", "useEnterKeys", "useKeyButtons"],
            [
                "  const form = useRef<HTMLFormElement>(null)",
                f'  useEnterKeys(form, {{ enter: "{enter}", enterLast: "{last}" }}, onRegister)',
                "  useKeyButtons()",
            ],
            'ref={form} data-pattern="%s" data-enter="next-field" noValidate' % name,
            "onSubmit={(event) => event.preventDefault()}",
        )
    return (
        ["useKeyButtons"],
        ["  useKeyButtons()"],
        'data-pattern="%s" noValidate' % name,
        "onSubmit={(event) => {\n        event.preventDefault()\n        onRegister()\n      }}",
    )
