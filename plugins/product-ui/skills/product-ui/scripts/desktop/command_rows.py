"""The rows of `## Command set`: the quick access toolbar, the file view and the ribbon, with their key tips."""

import conventions
from command_brief import (
    BACK_LABEL,
    CLIPBOARD,
    COLUMNS,
    EDITING,
    ENABLED,
    FILE_APP_TIPS,
    FILE_TIPS,
    FILE_VIEW,
    FIT_LABEL,
    HOME,
    INTRO,
    KEY_TIP,
    LATIN,
    NONE_WORDS,
    QUICK_ACCESS,
    RIBBON_TIPS,
    RUNS,
    SECTION_TITLE,
    VIEW,
    WORD_ITEM,
    ZOOM_GROUP,
    ZOOM_LABEL,
    CommandSetError,
    cell,
    find_section,
    items,
    keys_of,
    profile_keys,
    read_commands,
    read_file_view,
    table_rows,
    word_of,
)


def split_app_rows(rows, values, pid, has):
    """(own, overrides): the rows of the application's own commands, and `{operation: {"keys", "enabled", "runs"}}` from the rows that name a profile command.

    A row that names a command of the profile may give it keys where the profile gives none, a condition for
    `Enabled when` and the sentence of `Runs`; it stops the run when it changes a key the profile gives, or takes a key another command holds.
    The profile's help (F1) is not in the command set, so a row of the application's own may take that label and key.
    """
    by_label = {}
    for keys, label, action in profile_keys(values):
        if action != "help":
            by_label.setdefault(label, []).append(keys)
    op_of = {
        values[item]: op
        for op, item in WORD_ITEM.items()
        if values.get(item) not in (None, "", conventions.VOICE_TERMS)
    }
    owner = {
        keys: label for keys, label, action in profile_keys(values) if action != "help"
    }
    taken, own, overrides = {}, [], {}
    for row in rows:
        label = row["label"]
        op = op_of.get(label)
        if label in by_label or op:
            theirs = keys_of(values, op) if op else by_label.get(label, [])
            if not op or op not in has:
                raise CommandSetError(
                    f"`## Commands` row `{label}` is a command of the profile `{pid}` (keys: {', '.join(theirs) or 'none'}); "
                    f"list its action in `- Operations:` and take its keys from the profile"
                )
            if row["keys"] and theirs and set(row["keys"]) != set(theirs):
                raise CommandSetError(
                    f"`## Commands` row `{label}` is a command of the profile `{pid}` (keys: {', '.join(theirs)}); "
                    f"a row may give keys only to a profile command that has none"
                )
            keys = theirs or row["keys"]
            overrides[op] = {
                "keys": keys,
                "enabled": row["enabled"] if row["enabled_given"] else None,
                "runs": row["runs"].strip() or None,
            }
            added = [k for k in keys if k not in theirs]
        else:
            own.append(row)
            added = row["keys"]
        for k in added:
            if k in owner:
                raise CommandSetError(
                    f"`## Commands` row `{label}`: the key {k} is the profile `{pid}`'s key for `{owner[k]}`"
                )
            if k in taken:
                raise CommandSetError(
                    f"`## Commands` rows `{taken[k]}` and `{label}` take the key {k}"
                )
            taken[k] = label
    return own, overrides


def clash(a, b):
    return a.startswith(b) or b.startswith(a)


def free_tip(candidates, used, what):
    for c in candidates:
        if not any(clash(c, u) for u in used):
            return c
    raise CommandSetError(f"no key tip is free for {what}")


def assign_tips(entries, what):
    """Fills `keytip` of each entry dict, in place: fixed and explicit tips first, then the first free letter.

    An entry holds `label`, `keytip` ('' to choose one) and `hint`, the letters tried before A to Z.
    """
    used = []
    for e in entries:
        if e["keytip"]:
            if not KEY_TIP.match(e["keytip"]):
                raise CommandSetError(
                    f"the key tip `{e['keytip']}` of `{e['label']}` is one to three letters or digits"
                )
            hit = next((u for u in used if clash(e["keytip"], u[0])), None)
            if hit:
                raise CommandSetError(
                    f"the key tips of `{hit[1]}` and `{e['label']}` clash in {what}: {hit[0]} and {e['keytip']}"
                )
            used.append((e["keytip"], e["label"]))
    for e in entries:
        if not e["keytip"]:
            e["keytip"] = free_tip(
                e.get("hint", "") + LATIN,
                [u[0] for u in used],
                f"`{e['label']}` in {what}",
            )
            used.append((e["keytip"], e["label"]))


def make_row(place, tab, group, command):
    """One row of the section for a command: a dict with id, label, size, action, keys, keytip, enabled and runs."""
    return {
        "id": command["id"],
        "place": place,
        "tab": tab,
        "group": group,
        "label": command["label"],
        "size": command["size"],
        "action": command["action"],
        "keys": ", ".join(command["keys"]) if command["keys"] else "none",
        "keytip": command["keytip"] or "none",
        "enabled": command["enabled"],
        "runs": command["runs"],
    }


def build(lines, conv):
    """The rows of `## Command set` as dicts, in the order the section lists them."""
    if not conv or conv.get("rows") is None:
        raise CommandSetError(
            "meta.surface desktop needs a profile: set meta.profile (for example ms-office) in tokens.json"
        )
    values, pid = conv["values"], conv["profile"]
    rows_given, operations, collapse = read_commands(lines)
    pages = read_file_view(lines)
    has = set(operations)
    app_rows, over = split_app_rows(rows_given, values, pid, has)

    def keys_for(op):
        return over[op]["keys"] if op in over else keys_of(values, op)

    def enabled_for(op):
        return (over.get(op) or {}).get("enabled") or ENABLED.get(op, "always")

    def runs_for(op):
        return (over.get(op) or {}).get("runs") or RUNS[op]

    word = {
        op: word_of(values, op)
        for op in WORD_ITEM
        if op in has or word_of_safe(values, op) in pages
    }
    file_ops = [op for op in FILE_VIEW if op in word]
    rows = []

    quick = [op for op in QUICK_ACCESS if op in has]
    for n, op in enumerate(quick, 1):
        rows.append(
            make_row(
                "quick-access",
                "",
                "",
                {
                    "id": op,
                    "label": word[op],
                    "size": "small",
                    "action": op,
                    "keys": keys_for(op),
                    "keytip": str(n),
                    "enabled": enabled_for(op),
                    "runs": runs_for(op),
                },
            )
        )

    file_items = file_view_items(app_rows, word, keys_for, runs_for, file_ops, pages)
    for it in file_items:
        rows.append(
            make_row(
                "file-view",
                "",
                "",
                {
                    **it,
                    "size": "small" if it["id"] == "save" else "",
                    "enabled": enabled_for(it["id"]),
                },
            )
        )

    tabs = ribbon_tabs(app_rows, has, word, keys_for, enabled_for, runs_for)
    add_ribbon_rows(tabs, has, app_rows, collapse, rows)
    return rows


def add_ribbon_rows(tabs, has, app_rows, collapse, rows):
    """Order the tabs, check the groups `- Collapse:` names, and add the ribbon's rows to rows."""
    order = [t for t in tabs if t != HOME]
    if HOME in tabs:
        order.insert(0, HOME)
    if "zoom" in has and VIEW in order and not any(r["tab"] == VIEW for r in app_rows):
        order.remove(VIEW)
        order.append(VIEW)

    collapse_unknown = [g for g in collapse if not any(g in tabs[t] for t in tabs)]
    if collapse_unknown:
        raise CommandSetError(
            f"`- Collapse:` names {', '.join(collapse_unknown)}, which no group of `## Commands` or the operations has"
        )
    for tab in order:
        flat = [c for group in tabs[tab].values() for c in group]
        assign_tips(flat, f"the tab `{tab}`")
        for group, commands in tabs[tab].items():
            for c in commands:
                rows.append(make_row("ribbon", tab, group, c))


def file_view_items(app_rows, word, keys_for, runs_for, file_ops, pages):
    """The items of the file view, in order, with their key tips."""
    app_n = len(app_rows)
    file_items = [
        {
            "id": "back",
            "label": BACK_LABEL,
            "keytip": FILE_TIPS["back"],
            "action": "back",
            "keys": [],
            "runs": RUNS["back"],
        }
    ]
    file_items += [
        {
            "id": op,
            "label": word[op],
            "keytip": FILE_TIPS[op],
            "action": op,
            "keys": keys_for(op),
            "runs": runs_for(op),
        }
        for op in file_ops
    ]
    claimed = {word[op] for op in file_ops} | {BACK_LABEL}
    for name, page in pages.items():
        if name not in claimed:
            app_n += 1
            file_items.append(
                {
                    "id": f"app-{app_n:02d}",
                    "label": name,
                    "keytip": FILE_APP_TIPS.get(name, ""),
                    "action": "app",
                    "keys": [],
                    "runs": page,
                }
            )
    assign_tips(file_items, "the file view")
    return file_items


def ribbon_tabs(app_rows, has, word, keys_for, enabled_for, runs_for):
    """The ribbon's commands as tab -> group -> commands, with their key tips still to assign."""
    # tab -> group -> commands; the author's groups keep their order, the operations' groups join them
    tabs = {}

    def group_of(tab, group):
        return tabs.setdefault(tab, {}).setdefault(group, [])

    for n, row in enumerate(app_rows, 1):
        group_of(row["tab"], row["group"]).append(
            {
                "id": f"app-{n:02d}",
                "label": row["label"],
                "size": row["size"],
                "action": "app",
                "keys": row["keys"],
                "keytip": row["keytip"],
                "enabled": row["enabled"],
                "runs": row["runs"],
                "hint": "".join(c for c in row["tab"].upper() if c in LATIN),
            }
        )
    for name, members in (CLIPBOARD, EDITING):
        present = [(op, size) for op, size in members if op in has]
        if present:
            fresh = name not in tabs.get(HOME, {})
            bucket = group_of(HOME, name)
            bucket.extend(
                ribbon_entry(
                    word, op, size, keys_for(op), enabled_for(op), runs_for(op)
                )
                for op, size in present
            )
            if fresh and name == CLIPBOARD[0]:
                tabs[HOME] = {name: tabs[HOME].pop(name), **tabs[HOME]}
    if "zoom" in has:
        bucket = group_of(VIEW, ZOOM_GROUP)
        bucket.append(
            {
                "id": "zoom",
                "label": ZOOM_LABEL,
                "size": "menu",
                "action": "zoom",
                "keys": [],
                "keytip": RIBBON_TIPS["zoom"],
                "enabled": "always",
                "runs": RUNS["zoom"],
                "hint": "",
            }
        )
        bucket.append(
            {
                "id": "zoom-fit",
                "label": FIT_LABEL,
                "size": "large",
                "action": "zoom-fit",
                "keys": [],
                "keytip": RIBBON_TIPS["zoom-fit"],
                "enabled": "always",
                "runs": RUNS["zoom-fit"],
                "hint": "",
            }
        )
    return tabs


def word_of_safe(values, op):
    try:
        return word_of(values, op)
    except CommandSetError:
        return None


def ribbon_entry(word, op, size, keys, enabled, runs):
    return {
        "id": op,
        "label": word[op],
        "size": size,
        "action": op,
        "keys": keys,
        "keytip": RIBBON_TIPS[op],
        "enabled": enabled,
        "runs": runs,
        "hint": "",
    }


def command_set_lines(rows):
    out = [
        f"## {SECTION_TITLE}",
        "",
        INTRO,
        "",
        "| " + " | ".join(COLUMNS) + " |",
        "|" + "---|" * len(COLUMNS),
    ]
    for r in rows:
        cells = [
            r["id"],
            r["place"],
            r["tab"],
            r["group"],
            r["label"],
            r["size"],
            r["action"],
            r["keys"],
            r["keytip"],
            r["enabled"],
            r["runs"],
        ]
        out.append("| " + " | ".join(cell(c) for c in cells) + " |")
    return out + [""]


def read_command_set(lines):
    """The rows of `## Command set` as dicts keyed like COLUMNS in lower case (`enabled when` is `enabled`)."""
    found = find_section(lines, SECTION_TITLE)
    if not found:
        raise CommandSetError(
            "the brief has no `## Command set` section; run resolve.py first"
        )
    keys = (
        "id",
        "place",
        "tab",
        "group",
        "label",
        "size",
        "action",
        "keys",
        "keytip",
        "enabled",
        "runs",
    )
    return [
        dict(zip(keys, c))
        for c in table_rows(lines[found[0] + 1 : found[1]])
        if len(c) == len(COLUMNS)
    ]


def status_items(value):
    left, _, right = (value or "").partition("/")
    return (
        [p for p in items(left) if p not in NONE_WORDS],
        [p for p in items(right) if p not in NONE_WORDS],
    )
