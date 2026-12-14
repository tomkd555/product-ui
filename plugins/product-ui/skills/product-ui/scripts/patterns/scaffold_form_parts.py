"""The foot actions and the error summary the form skeletons share, and the field groups and HTML skeleton of master.form."""

from scaffold_lines import (
    field_html,
    field_jsx,
    head_lines,
    js,
    register_words,
    screen_title,
    shortcut,
)


def foot_actions(values, stack, pad):
    """The registration button of an entry form whose conventions show no function keys; the function-key row holds it otherwise."""
    if values["keys.display"] != "none":
        return [
            pad
            + (
                "{/* the registration runs by its function key and by its button in the row (action.function-keys) */}"
                if stack == "shadcn"
                else "<!-- the registration runs by its function key and by its button in the row (action.function-keys) -->"
            )
        ], []
    create, word = register_words(values)
    block = values["waiting.block"]
    key = shortcut(values, "register")
    marks = 'type="submit" data-action="register"' + (
        f' data-key="{key["keys"]}"' if key else ""
    )
    if stack == "shadcn":
        attrs = (
            marks
            + (' data-guard="button"' if block == "button" else "")
            + (" disabled={register.busy}" if block != "none" else "")
        )
        label = (
            word
            if create == word
            else f'{{mode === "create" ? {js(create)} : {js(word)}}}'
        )
        out = [
            f'{pad}<div className="flex gap-2">',
            f"{pad}  <Button {attrs}>{label}</Button>",
            f"{pad}</div>",
        ]
        if block == "screen":
            out.append(
                f'{pad}{{register.busy && <div data-guard="screen" aria-busy="true" className="fixed inset-0 z-50 bg-background/60" />}}'
            )
        return out, ["Button"]
    attrs = marks + (' data-guard="button"' if block == "button" else "")
    out = [
        f'{pad}<div class="flex gap-2">',
        f"{pad}  <button {attrs}>{create}</button>",
        f"{pad}</div>",
    ]
    if create != word:
        out.insert(
            1, f"{pad}  <!-- {create} on a new record, {word} on an existing one -->"
        )
    if block == "screen":
        out.append(
            f'{pad}<!-- while the registration runs: <div data-guard="screen" aria-busy="true" class="fixed inset-0 z-50 bg-background/60"></div> -->'
        )
    return out, []


def error_summary(values, stack, pad):
    """The summary above an entry form whose conventions show an input error at the top as well as beside its field."""
    if values["messages.error"] != "top-and-field":
        return []
    if stack == "shadcn":
        return [
            f"{pad}{{Object.values(errors).some(Boolean) && (",
            f'{pad}  <p role="alert" data-message="error" tabIndex={{-1}} className="rounded-md border border-destructive px-4 py-3 text-sm text-destructive">',
            f"{pad}    入力内容を確認してください。",
            f"{pad}  </p>",
            f"{pad})}}",
            f"{pad}{{/* on a registration with errors, move the focus to this summary; each error also shows beside its field */}}",
        ]
    return [
        f"{pad}<!-- when the registration finds errors, above the fields and with the focus on it: -->",
        f'{pad}<p role="alert" data-message="error" tabindex="-1" class="rounded-md border border-destructive px-4 py-3 text-sm text-destructive">入力内容を確認してください。</p>',
    ]


def master_group_fields(grouped, html, cls, lead, required, mark):
    """The fields of the form, group by group."""
    body = []
    for n, (group, props) in enumerate(grouped):
        pad = " " * ((2 if html else 6) + (2 if group else 0))
        if group:
            body += [
                f'{pad[:-2]}<fieldset {cls}="space-y-4">',
                f'{pad}<legend data-pattern-slot="group" {cls}="text-base font-semibold">{group}</legend>',
            ]
        body.append(f'{pad}<div {cls}="grid gap-x-6 gap-y-4 sm:grid-cols-2">')
        for slot_name, label in (lead if n == 0 else []) + [
            ("field", p) for p in props
        ]:
            body += (
                field_html(pad + "  ", slot_name, label, label in required, mark)
                if html
                else field_jsx(pad + "  ", slot_name, label, label in required, mark)
            )
        body.append(f"{pad}</div>")
        if group:
            body.append(f"{pad[:-2]}</fieldset>")
    return body


def master_html(values, result, pattern, stack, note, body):
    """The skeleton of master.form in plain HTML."""
    enter = ' data-enter="next-field"' if values["keys.enter"] == "next-field" else ""
    out = (
        head_lines(result, pattern, stack)
        + [
            f'<form data-pattern="{pattern["id"]}"{enter} novalidate class="space-y-8">',
            f"  <!-- {note} -->",
            f'  <h2 data-pattern-slot="heading" class="text-xl font-semibold">{screen_title(result)}</h2>',
        ]
        + error_summary(values, stack, "  ")
        + body
    )
    out += foot_actions(values, stack, "  ")[0] + ["</form>"]
    if values["keys.enter"] == "next-field":
        out.append(
            "<!-- Enter moves to the next field and Shift+Enter to the previous one; in the last field it "
            + ("registers" if values["keys.enter_last"] == "register" else "stays")
            + " (Conventions, keys.enter and keys.enter_last). On this stack the key handling is written by hand. -->"
        )
    return "\n".join(out + [""])
