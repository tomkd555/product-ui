"""The skeleton of entry.slip, and the field groups of master.form."""

import brief_sections
from scaffold_form_parts import error_summary, foot_actions  # noqa: E402
from scaffold_lines import (
    entry_hooks,
    field_html,
    field_jsx,
    head_lines,
    import_lines,
    js,
    mark_html,
    number_lines,
    register_words,
    screen_title,
    shortcut,
)
from scaffold_tree import fields_of


def slip_parts(result, fields, values):
    """The parts of a slip the skeleton lays out: (number, status, item, header, line_fields, totals, auto, required, mark, insert, remove, add, add_key)."""
    rows = result["slots"]
    one = lambda s: (fields_of(rows, s) or [None])[0]  # noqa: E731
    number, status, item = one("number"), one("status"), one("line-item")
    header, line_fields, totals = (
        fields_of(rows, "header-field"),
        fields_of(rows, "line-field"),
        fields_of(rows, "total"),
    )
    auto, required, mark = (
        set(brief_sections.names(fields.get("auto"))),
        set(brief_sections.names(fields.get("required"))),
        values["required_mark"],
    )
    insert, remove, add = (
        shortcut(values, "row-insert"),
        shortcut(values, "row-delete"),
        shortcut(values, "row-new"),
    )
    add_key = f' data-key="{add["keys"]}"' if add else ""
    return (
        number,
        status,
        item,
        header,
        line_fields,
        totals,
        auto,
        required,
        mark,
        insert,
        remove,
        add,
        add_key,
    )


def skeleton_slip(name, result, pattern, fields, values, stack):
    parts = slip_parts(result, fields, values)
    (
        number,
        status,
        item,
        header,
        line_fields,
        totals,
        auto,
        required,
        mark,
        insert,
        remove,
        add,
        add_key,
    ) = parts
    if stack == "html":
        return slip_html(result, pattern, stack, values, parts)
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
        ["FormField", "LineGrid", "Input", "TableCell"] + imports + foot_imports
    )
    out += [
        "",
        "type Item = Record<string, unknown>",
        "type Errors = Record<string, string | undefined>",
        "",
        f"export function {name}({{",
        "  item,",
        "  lines,",
        "  totals,",
        "  errors = {},",
        "  onField,",
        "  onLines,",
        "  blankLine,",
        "  onRegister,",
        "}: {",
        "  item: Item",
        "  lines: Item[]",
        "  totals: Item",
        "  errors?: Errors",
        "  onField: (name: string, value: string) => void",
        "  onLines: (lines: Item[]) => void",
        "  blankLine: () => Item",
        "  onRegister: () => void" + (" | Promise<void>" if guard else ""),
        "}) {",
    ] + hooks
    if values["keys.display"] == "none" and len(set(register_words(values))) == 2:
        out[out.index("  onRegister,")] = "  onRegister,\n  mode,"
        out[out.index("  errors?: Errors")] = (
            '  errors?: Errors\n  mode: "create" | "edit"'
        )
    out += [
        "  return (",
        f'    <form {form_attrs} className="space-y-6" {submit}>',
        "      {/* where this slip is the whole page, the heading below is the page title: make it the h1 and keep the attribute */}",
        f'      <h2 data-pattern-slot="heading" className="text-xl font-semibold">{screen_title(result)}</h2>',
    ]
    out += error_summary(values, stack, "      ") + [
        '      <div className="grid gap-x-6 gap-y-4 sm:grid-cols-2 lg:grid-cols-3">'
    ]
    out += slip_header_fields(stack, number, status, required, mark, header)
    out += slip_line_grid_head(item, line_fields, required, insert, remove, add)
    out += slip_line_grid_rows(mark, item, required, line_fields, auto, totals)
    out += ["      </dl>"] + foot + ["    </form>", "  )", "}", ""]
    return "\n".join(out)


def slip_line_grid_head(item, line_fields, required, insert, remove, add):
    """The JSX that opens the line grid: its columns and the keys of its rows."""
    out = []
    out += [
        "      </div>",
        "      {/* the control of each field follows its value: a date, a number aligned to the end, a select, a code with its lookup */}",
        "      <LineGrid",
        "        lines={lines}",
        "        onChange={onLines}",
        "        blank={blankLine}",
        "        columns={[",
    ]
    for f in [item] + line_fields:
        flags = "" if f not in required else ", required: true"
        out.append(f"          {{ label: {js(f)}{flags} }},")
    out.append("        ]}")
    if insert:
        out.append(
            f"        insert={{{{ keys: {js(insert['keys'])}, label: {js(insert['label'])} }}}}"
        )
    if remove:
        out.append(
            f"        remove={{{{ keys: {js(remove['keys'])}, label: {js(remove['label'])} }}}}"
        )
    if add:
        out.append(
            f"        add={{{{ keys: {js(add['keys'])}, label: {js(add['label'])} }}}}"
        )
    return out


def slip_header_fields(stack, number, status, required, mark, header):
    """The JSX of the slip's number, status and header fields."""
    out = []
    out += number_lines(stack, "        ", number)
    if status:
        out += field_jsx("        ", "status", status, status in required, mark)
    for f in header:
        out += field_jsx("        ", "header-field", f, f in required, mark)
    return out


def slip_line_grid_rows(mark, item, required, line_fields, auto, totals):
    """The JSX of the line grid's rows and of the totals under it."""
    out = []
    out += [
        f'        requiredMark="{mark}"',
        "      >",
        "        {(line, set) => (",
        "          <>",
        f'            <TableCell data-pattern-slot="line-item" data-pattern-field="{item}" className="py-0.5">',
        f'              <Input className="h-8" aria-label={js(item)}{" required" if item in required else ""} value={{String(line[{js(item)}] ?? "")}} '
        f"onChange={{(event) => set({{ [{js(item)}]: event.target.value }})}} />",
        "            </TableCell>",
    ]
    for f in line_fields:
        if f in auto:
            out += [
                f'            <TableCell data-pattern-slot="line-field" data-pattern-field="{f}" data-auto="true" className="py-0.5">',
                f'              {{String(line[{js(f)}] ?? "")}}',
                "            </TableCell>",
            ]
        else:
            out += [
                f'            <TableCell data-pattern-slot="line-field" data-pattern-field="{f}" className="py-0.5">',
                f'              <Input className="h-8" aria-label={js(f)}{" required" if f in required else ""} value={{String(line[{js(f)}] ?? "")}} '
                f"onChange={{(event) => set({{ [{js(f)}]: event.target.value }})}} />",
                "            </TableCell>",
            ]
    out += [
        "          </>",
        "        )}",
        "      </LineGrid>",
        "      {/* a column of numbers takes numeric: true, and its cell or its input text-right tabular-nums */}",
        "      {/* before the registration, leave out the lines the reader left empty */}",
        '      <dl className="ml-auto w-full max-w-xs space-y-1">',
    ]
    for n, t in enumerate(totals):
        weight = " font-semibold" if n == len(totals) - 1 else ""
        out += [
            f'        <div className="flex justify-between gap-4{weight}">',
            f'          <dt className="text-muted-foreground">{t}</dt>',
            f'          <dd data-pattern-slot="total" className="tabular-nums">{{String(totals[{js(t)}] ?? "")}}</dd>',
            "        </div>",
        ]
    return out


def slip_html(result, pattern, stack, values, parts):
    """The skeleton of entry.slip in plain HTML."""
    (
        number,
        status,
        item,
        header,
        line_fields,
        totals,
        auto,
        required,
        mark,
        insert,
        remove,
        add,
        add_key,
    ) = parts
    out = head_lines(result, pattern, stack)
    enter = ' data-enter="next-field"' if values["keys.enter"] == "next-field" else ""
    out += [
        f'<form data-pattern="{pattern["id"]}"{enter} novalidate class="space-y-6">',
        "  <!-- where this slip is the whole page, the heading below is the page title: make it the h1 and keep the attribute -->",
        f'  <h2 data-pattern-slot="heading" class="text-xl font-semibold">{screen_title(result)}</h2>',
    ]
    out += error_summary(values, stack, "  ") + [
        '  <div class="grid gap-x-6 gap-y-4 sm:grid-cols-2 lg:grid-cols-3">'
    ]
    out += number_lines(stack, "    ", number)
    if status:
        out += field_html("    ", "status", status, status in required, mark)
    for f in header:
        out += field_html("    ", "header-field", f, f in required, mark)
    out += [
        "  </div>",
        "  <!-- the control of each field follows its value: a date, a number aligned to the end, a select, a code with its lookup -->",
        '  <table class="w-full">',
        "    <thead>",
        "      <tr>",
    ]
    end = ' class="text-right"'
    out += [
        f"        <th{end if f in auto else ''}>{f}{mark_html(mark) if f in required else ''}</th>"
        for f in [item] + line_fields
    ]
    out += [
        '        <th><span class="sr-only">行の操作</span></th>',
        "      </tr>",
        "    </thead>",
        "    <tbody>",
        "      <!-- one per line -->",
        "      <tr>",
        f'        <td data-pattern-slot="line-item" data-pattern-field="{item}"><input aria-label="{item}" name="{item}" value="{{{{{item}}}}}"{" required" if item in required else ""}></td>',
    ]
    for f in line_fields:
        if f in auto:
            out.append(
                f'        <td data-pattern-slot="line-field" data-pattern-field="{f}" data-auto="true">{{{{{f}}}}}</td>'
            )
        else:
            out.append(
                f'        <td data-pattern-slot="line-field" data-pattern-field="{f}"><input aria-label="{f}" name="{f}" value="{{{{{f}}}}}"{" required" if f in required else ""}></td>'
            )
    out += slip_html_row_keys_and_totals(insert, pattern, remove, add_key, add, totals)
    out.append("  </dl>")
    out += foot_actions(values, stack, "  ")[0]
    out.append("</form>")
    if values["keys.enter"] == "next-field":
        out.append(
            "<!-- Enter moves to the next field and Shift+Enter to the previous one; in the last field it "
            + ("registers" if values["keys.enter_last"] == "register" else "stays")
            + " (Conventions, keys.enter and keys.enter_last). On this stack the key handling is written by hand. -->"
        )
    return "\n".join(out + [""])


def slip_html_row_keys_and_totals(insert, pattern, remove, add_key, add, totals):
    """The HTML of the row keys of the lines table, and of the totals under it."""
    out = []
    out.append("        <td>")
    if insert:
        out.append(
            f'          <button type="button" data-pattern-slot="line-action" data-key="{insert["keys"]}">{insert["label"]}</button>'
        )
    key = f' data-key="{remove["keys"]}"' if remove else ""
    out += [
        f'          <button type="button" data-pattern-slot="line-action"{key}>{remove["label"] if remove else pattern["labels"]["line_remove"]}</button>',
        "        </td>",
        "      </tr>",
        "    </tbody>",
        "  </table>",
        f'  <button type="button" data-pattern-slot="line-action"{add_key}>{add["label"] if add else pattern["labels"]["line_add"]}</button>',
        '  <dl class="ml-auto w-full max-w-xs space-y-1">',
    ]
    for n, t in enumerate(totals):
        weight = " font-semibold" if n == len(totals) - 1 else ""
        out += [
            f'    <div class="flex justify-between gap-4{weight}">',
            f'      <dt class="text-muted-foreground">{t}</dt>',
            f'      <dd data-pattern-slot="total" class="tabular-nums">{{{{{t}}}}}</dd>',
            "    </div>",
        ]
    return out
