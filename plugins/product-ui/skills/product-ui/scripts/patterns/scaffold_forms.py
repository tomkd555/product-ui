"""The skeletons of master.form, the search conditions, the function keys and the confirmations."""

import brief_sections
import conventions
from scaffold_form_parts import (
    error_summary,
    foot_actions,
    master_group_fields,
    master_html,
)
from scaffold_lines import (
    entry_hooks,
    field_html,
    field_jsx,
    head_lines,
    import_lines,
    js,
    register_words,
    screen_title,
    shortcut,
    word_of,
)
from scaffold_tree import Expr, fields_of


def skeleton_master(name, result, pattern, fields, values, stack):
    rows = result["slots"]
    one = lambda s: (fields_of(rows, s) or [None])[0]  # noqa: E731
    ident, status, shown = one("name"), one("status"), fields_of(rows, "field")
    required, mark = (
        set(brief_sections.names(fields.get("required"))),
        values["required_mark"],
    )
    grouped = [
        (g, [p for p in props if p in shown])
        for g, props in brief_sections.groups(fields.get("groups"))
    ] or [(None, shown)]
    lead = [("name", ident)] + ([("status", status)] if status else [])
    html = stack == "html"
    cls = "class" if html else "className"
    body = master_group_fields(grouped, html, cls, lead, required, mark)
    note = "where this form is the whole page, the heading below is the page title: make it the h1 and keep the attribute"
    if html:
        return master_html(values, result, pattern, stack, note, body)
    imports, hooks, form_attrs, submit = entry_hooks(values, pattern["id"])
    foot, foot_imports = foot_actions(values, stack, "      ")
    guard = values["keys.display"] == "none" and values["waiting.block"] != "none"
    if guard:
        hooks = ["  const register = useSubmitGuard(onRegister)"] + [
            h.replace(", onRegister)", ", register.run)") for h in hooks
        ]
        submit = submit.replace("onRegister()", "void register.run()")
        imports = imports + ["useSubmitGuard"]
    out = head_lines(result, pattern, stack) + import_lines(
        ["FormField", "Input"] + imports + foot_imports
    )
    out += [
        "",
        "type Item = Record<string, unknown>",
        "type Errors = Record<string, string | undefined>",
        "",
        f"export function {name}({{",
        "  item,",
        "  errors = {},",
        "  onField,",
        "  onRegister,",
        "}: {",
        "  item: Item",
        "  errors?: Errors",
        "  onField: (name: string, value: string) => void",
        "  onRegister: () => void" + (" | Promise<void>" if guard else ""),
        "}) {",
    ] + hooks
    if values["keys.display"] == "none" and len(set(register_words(values))) == 2:
        out[out.index("  onRegister,")] = "  onRegister,\n  mode,"
        out[out.index("  errors?: Errors")] = (
            '  errors?: Errors\n  mode: "create" | "edit"'
        )
    out += (
        [
            "  return (",
            f'    <form {form_attrs} className="space-y-8" {submit}>',
            f"      {{/* {note} */}}",
            f'      <h2 data-pattern-slot="heading" className="text-xl font-semibold">{screen_title(result)}</h2>',
        ]
        + error_summary(values, stack, "      ")
        + body
    )
    out += [
        "      {/* the control of each field follows its value: a date, a number aligned to the end, a select, a code with its lookup */}"
    ]
    out += foot + ["    </form>", "  )", "}", ""]
    return "\n".join(out)


def skeleton_conditions(name, result, pattern, fields, values, stack):
    listed = fields_of(result["slots"], "condition")
    search, clear = (
        word_of(values, "search", pattern["labels"]["search"]),
        word_of(values, "clear", pattern["labels"]["clear"]),
    )
    key = shortcut(values, "search")
    key_attr = f' data-key="{key["keys"]}"' if key else ""
    if stack == "html":
        out = head_lines(result, pattern, stack) + [
            f'<form data-pattern="{pattern["id"]}" role="search" class="flex flex-wrap items-end gap-x-4 gap-y-3">'
        ]
        for c in listed:
            out += field_html("  ", "condition", c, False, "text", field=False)
        out += [
            f'  <button type="submit" data-pattern-slot="search" data-action="search"{key_attr}>{search}</button>',
            f'  <button type="button" data-pattern-slot="clear" data-action="clear">{clear}</button>',
            "</form>",
        ]
        return "\n".join(out + [""])
    out = head_lines(result, pattern, stack) + import_lines(
        ["FormField", "Input", "Button"]
    )
    out += [
        "",
        f"export function {name}({{",
        "  values,",
        "  onChange,",
        "  onSearch,",
        "  onClear,",
        "}: {",
        "  values: Record<string, string>",
        "  onChange: (name: string, value: string) => void",
        "  onSearch: () => void",
        "  onClear: () => void",
        "}) {",
        "  return (",
        "    <form",
        f'      data-pattern="{pattern["id"]}"',
        '      role="search"',
        '      className="flex flex-wrap items-end gap-x-4 gap-y-3"',
        "      onSubmit={(event) => {",
        "        event.preventDefault()",
        "        onSearch()",
        "      }}",
        "    >",
    ]
    for c in listed:
        out += field_jsx(
            "      ",
            "condition",
            c,
            False,
            "text",
            source="values",
            change="onChange",
            field=False,
            errors=False,
        )
    out += [
        f'      <Button type="submit" data-pattern-slot="search" data-action="search"{key_attr}>',
        f"        {search}",
        "      </Button>",
        '      <Button type="button" variant="outline" data-pattern-slot="clear" data-action="clear" onClick={onClear}>',
        f"        {clear}",
        "      </Button>",
        "    </form>",
        "  )",
        "}",
        "",
    ]
    return "\n".join(out)


def skeleton_function_keys(name, result, pattern, fields, values, stack):
    listed = values.get("keys.function") or []
    block = values["waiting.block"]
    guard = block != "none"
    toolbar = values["keys.display"] == "toolbar"
    if stack == "html":
        cls = (
            "flex flex-wrap gap-2 border-b border-border py-3"
            if toolbar
            else "sticky bottom-0 z-10 flex flex-wrap gap-2 border-t border-border bg-background py-3"
        )
        out = head_lines(result, pattern, stack) + [
            f'<div data-pattern="{pattern["id"]}" role="toolbar" aria-label="ファンクションキー" class="{cls}">'
        ]
        for k in listed:
            extra = (
                ' data-guard="button"'
                if block == "button" and k["action"] == "register"
                else ""
            )
            out.append(
                f'  <button type="button" data-pattern-slot="key" data-key="{k["key"]}" data-action="{k["action"]}"{extra}>'
                f'<kbd class="font-sans text-sm text-muted-foreground">{k["key"]}</kbd> {k["label"]}</button>'
            )
        out += [
            "</div>",
            "<!-- each key runs its button, and the browser's own action for that key is stopped; on this stack the key handling is written by hand -->",
        ]
        return "\n".join(out + [""])
    actions = []
    for k in listed:
        if k["action"] not in actions:
            actions.append(k["action"])
    guarded = guard and "register" in actions
    out = head_lines(result, pattern, stack) + import_lines(
        ["FunctionKey", "FunctionKeys"] + (["useSubmitGuard"] if guarded else [])
    )
    out += ["", f"export function {name}({{", "  on,", "}: {", "  on: {"]
    out += [
        f"    {a}: () => void"
        + (" | Promise<void>" if guarded and a == "register" else "")
        for a in actions
    ]
    out += ["  }", "}) {"] + (
        ["  const register = useSubmitGuard(on.register)"] if guarded else []
    )
    out += [
        "  return (",
        f'    <FunctionKeys data-pattern="{pattern["id"]}"'
        + (' className="static border-t-0 border-b"' if toolbar else "")
        + ">",
    ]
    for k in listed:
        if guarded and k["action"] == "register":
            handler = (
                ' data-guard="button"' if block == "button" else ""
            ) + " disabled={register.busy} onClick={() => void register.run()}"
        else:
            handler = f" onClick={{on.{k['action']}}}"
        out += [
            f'      <FunctionKey data-pattern-slot="key" keyName="{k["key"]}" data-action="{k["action"]}"{handler}>',
            f"        {k['label']}",
            "      </FunctionKey>",
        ]
    if guarded and block == "screen":
        out.append(
            '      {register.busy && <div data-guard="screen" aria-busy="true" className="fixed inset-0 z-50 bg-background/60" />}'
        )
    out += ["    </FunctionKeys>", "  )", "}", ""]
    return "\n".join(out)


def skeleton_confirm(name, result, pattern, fields, values, stack):
    always = values["confirm.register"] == "always"
    sentence = (
        values["confirm.sentence"] if values["confirm.sentence"] != "none" else None
    )
    cancel = values["confirm.buttons"][1]
    (create, save), delete = register_words(values), word_of(values, "delete", "削除")
    said = lambda w: sentence.replace(conventions.OPERATION, w) if sentence else None  # noqa: E731
    agree = lambda w: values["confirm.buttons"][0].replace(conventions.OPERATION, w)  # noqa: E731
    if stack == "html":
        out = head_lines(result, pattern, stack)
        for operation, w in ([("register", create)] if always else []) + [
            ("delete", delete)
        ]:
            out += [
                f'<dialog data-pattern="{pattern["id"]}" data-confirm="{operation}">',
                f'  <h2 data-pattern-slot="title">{{{{object}}}}の{w}</h2>',
            ]
            if said(w):
                out.append(f'  <p data-pattern-slot="message">{said(w)}</p>')
            if operation == "delete":
                out.append(
                    "  <!-- name the record that goes, and say that it cannot be restored -->"
                )
            out += [
                f'  <button type="button" data-pattern-slot="cancel">{cancel}</button>',
                f'  <button type="button" data-pattern-slot="confirm">{agree(w)}</button>',
                "</dialog>",
            ]
        return "\n".join(out + [""])
    out = head_lines(result, pattern, stack) + import_lines(
        ["ConfirmDialog", "ReactNode"]
    )
    props = ["  open: boolean", "  onOpenChange: (open: boolean) => void"]
    if always:
        modes = create != save
        word = "${word}" if modes else save
        out += confirm_register_head(name, create, save, modes, props)
        out += confirm_register_props(word, said, save, modes, agree, cancel)
    out += confirm_delete_dialog(name, props, delete, said, agree, cancel)
    return "\n".join(out)


def confirm_register_head(name, create, save, modes, props):
    """The doc comment and the signature of the confirmation before a registration."""
    out = []
    out += (
        [
            "",
            "/** The step before a registration. `object` is the name of what is registered (受注伝票)"
            + (
                f"; `mode` gives the word: {create} on a new record, {save} on an existing one. */"
                if modes
                else ". */"
            ),
            f"export function {name}Register({{",
            "  open,",
            "  onOpenChange,",
            "  object,",
        ]
        + (["  mode,"] if modes else [])
        + ["  onConfirm,", "}: {"]
        + props
        + ["  object: string"]
        + (['  mode: "create" | "edit"'] if modes else [])
        + ["  onConfirm: () => void", "}) {"]
    )
    out += (
        [f'  const word = mode === "create" ? {js(create)} : {js(save)}']
        if modes
        else []
    )
    return out


def confirm_register_props(word, said, save, modes, agree, cancel):
    """The JSX props of the confirmation before a registration: its title, sentence and buttons."""
    out = []
    out += [
        "  return (",
        "    <ConfirmDialog",
        '      data-confirm="register"',
        "      open={open}",
        "      onOpenChange={onOpenChange}",
        f"      title={{`${{object}}の{word}`}}",
    ]
    if said(save):
        out.append(
            f"      description={{`{said(word)}`}}"
            if modes
            else f"      description={js(said(save))}"
        )
    label = agree(word)
    out += [
        f"      confirmLabel={{`{label}`}}"
        if modes and "${" in label
        else f"      confirmLabel={js(agree(save))}",
        f"      cancelLabel={js(cancel)}",
        "      onConfirm={onConfirm}",
        "    />",
        "  )",
        "}",
    ]
    return out


def confirm_delete_dialog(name, props, delete, said, agree, cancel):
    """The JSX of the confirmation before a deletion."""
    out = []
    out += (
        [
            "",
            "/**",
            " * The step before a deletion. `target` names the record that goes (受注伝票 SO-1042), and `consequence` says what the",
            " * reader loses: that the record cannot be restored, and what goes with it.",
            " */",
            f"export function {name}Delete({{",
            "  open,",
            "  onOpenChange,",
            "  target,",
            "  consequence,",
            "  onConfirm,",
            "}: {",
        ]
        + props
        + [
            "  target: string",
            "  consequence: ReactNode",
            "  onConfirm: () => void",
            "}) {",
            "  return (",
            "    <ConfirmDialog",
            '      data-confirm="delete"',
            "      open={open}",
            "      onOpenChange={onOpenChange}",
            f"      title={{`${{target}}の{delete}`}}",
        ]
    )
    if said(delete):
        out += [
            "      description={",
            "        <>",
            f"          {said(delete)}",
            "          {consequence}",
            "        </>",
            "      }",
        ]
    else:
        out.append("      description={consequence}")
    out += [
        f"      confirmLabel={js(agree(delete))}",
        f"      cancelLabel={js(cancel)}",
        "      destructive",
        "      onConfirm={onConfirm}",
        "    />",
        "  )",
        "}",
        "",
    ]
    return out


def attr_jsx(name, value):
    if name == "class":
        name = "className"
    if isinstance(value, Expr):
        return f"{name}={{{value.jsx}}}"
    return f'{name}="{value}"'


def attr_html(name, value):
    return f'{name}="{value.html if isinstance(value, Expr) else value}"'
