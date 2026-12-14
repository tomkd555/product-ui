"""The skeleton tree's nodes and the skeletons of process.closing and process.import."""

import resolve

command_set = resolve.command_set


UI_IMPORT = {
    "Table": "table",
    "TableHeader": "table",
    "TableBody": "table",
    "TableRow": "table",
    "TableHead": "table",
    "TableCell": "table",
    "Badge": "badge",
    "Card": "card",
    "CardHeader": "card",
    "CardTitle": "card",
    "CardContent": "card",
    "Button": "button",
}


class El:
    def __init__(self, tag, attrs=None, children=None, html=None):
        self.tag, self.html = tag, html or tag.lower()
        self.attrs = attrs or []
        self.children = children or []


class Field:
    def __init__(self, label):
        self.label = label


class Text:
    def __init__(self, text):
        self.text = text


class Note:
    def __init__(self, text):
        self.text = text


class Loop:
    """The child repeated once per item; in JSX it takes `key`."""

    def __init__(self, child):
        self.child = child


class Expr:
    def __init__(self, jsx, html):
        self.jsx, self.html = jsx, html


class Cond:
    """`empty` when the collection holds no item, `filled` otherwise; the parts around it stay in both cases."""

    def __init__(self, empty, filled):
        self.empty, self.filled = empty, filled


def slot(name, field=None, tag="span", cls=None, children=None, html=None, extra=None):
    attrs = [("data-pattern-slot", name)]
    if field == "placeholder":
        field = None
    if field:
        attrs.append(("data-pattern-field", field))
    if cls:
        attrs.append(("class", cls))
    attrs += extra or []
    return El(
        tag,
        attrs,
        children if children is not None else ([Field(field)] if field else []),
        html,
    )


def badge(field, slot_name):
    inner = El("span", [("data-pattern-slot", "label")], [Field(field)])
    return El(
        "span",
        [("data-pattern-slot", slot_name), ("data-pattern-field", field)],
        [
            El(
                "Badge",
                [("data-pattern", "status.badge"), ("variant", "outline")],
                [inner],
                html="span",
            )
        ],
    )


def fields_of(rows, slot_id):
    return [shows for sid, shows, _ in rows if sid == slot_id]


def empty_state(obj):
    return El(
        "div",
        [("data-pattern", "state.empty"), ("class", "py-8")],
        [
            El(
                "p",
                [("data-pattern-slot", "title"), ("class", "font-semibold")],
                [Text(f"{obj}はありません。")],
            ),
            Note(
                f"after a search or filter that matched nothing: 該当する{obj}はありません。 with the search and the filters kept above it, and no create button"
            ),
            Note(
                "optional slot action: the action that adds the first one, first use only"
            ),
        ],
    )


def closing_table(one, rows):
    """The table of the targets the closing covers."""
    cols = (
        [("name", one("name"))]
        + ([("status", one("status"))] if one("status") else [])
        + [("property", f) for f in fields_of(rows, "property")]
    )
    head = El(
        "TableRow",
        [],
        [El("TableHead", [], [Text(f)], html="th") for _, f in cols],
        html="tr",
    )
    cells = []
    for sid, f in cols:
        if sid == "name":
            cells.append(
                El(
                    "TableCell",
                    [
                        ("data-pattern-slot", "name"),
                        ("data-pattern-field", f),
                        ("class", "font-semibold"),
                    ],
                    [Field(f)],
                    html="td",
                )
            )
        elif sid == "status":
            cells.append(El("TableCell", [], [badge(f, "status")], html="td"))
        else:
            cells.append(
                El(
                    "TableCell",
                    [("data-pattern-slot", "property"), ("data-pattern-field", f)],
                    [Field(f)],
                    html="td",
                )
            )
    body = El(
        "TableBody", [], [Loop(El("TableRow", [], cells, html="tr"))], html="tbody"
    )
    return El(
        "Table",
        [],
        [El("TableHeader", [], [head], html="thead"), body],
        html="table",
    )


def build_process_closing(one, rows, section, pid, obj):
    """The skeleton tree of process.closing: (root, needs_items)."""
    return El(
        "section",
        [("data-pattern", pid), ("class", "space-y-4")],
        [
            Note(
                "where the closing is the whole page, the heading below is the page title: make it the h1 and keep the attribute"
            ),
            El(
                "h2",
                [
                    ("data-pattern-slot", "heading"),
                    ("class", "text-xl font-semibold"),
                ],
                [Text(section or obj)],
            ),
            El(
                "div",
                [
                    ("data-pattern-slot", "period"),
                    ("class", "flex flex-wrap items-end gap-4"),
                ],
                [
                    Note(
                        "the period or the closing date this run closes, as a labelled control"
                    )
                ],
            ),
            Note(
                "optional slot blocker: what stands in the way of the closing, with its count and a link to the list of those records"
            ),
            Cond(
                empty_state(obj),
                closing_table(one, rows),
            ),
            Note(
                "align number columns to the end with tabular-nums; a closed target shows its state as a status word"
            ),
            El(
                "div",
                [("class", "flex flex-wrap gap-2")],
                [
                    El(
                        "Button",
                        [("data-pattern-slot", "run"), ("type", "button")],
                        [
                            Note(
                                "the closing's own word (締切, 仮締め); it opens the confirmation (feedback.confirm), whose message states "
                                "what the closing covers and whether it can be released"
                            )
                        ],
                        html="button",
                    ),
                    Note(
                        "optional slot release: the release of a closing (締切の取消, 仮締め解除), on a closed period, for the roles that may run it"
                    ),
                ],
            ),
        ],
    ), True


def mapping_table(one, rows, labels, obj):
    """The table that maps the columns of the file to the fields of the object."""
    mapped = [("key", one("key"))] + [
        ("mapping", f) for f in fields_of(rows, "mapping")
    ]
    head = El(
        "TableRow",
        [],
        [
            El("TableHead", [], [Text(labels["file_column"])], html="th"),
            El(
                "TableHead",
                [],
                [Text(labels["field"].replace("{object}", obj))],
                html="th",
            ),
        ],
        html="tr",
    )
    pairs = [
        El(
            "TableRow",
            [],
            [
                El(
                    "TableCell",
                    [],
                    [
                        Note(
                            "the column of the file that fills this field; one that matches the field by name is chosen for the reader"
                        )
                    ],
                    html="td",
                ),
                El(
                    "TableCell",
                    [("data-pattern-slot", sid), ("data-pattern-field", f)],
                    [Text(f)],
                    html="td",
                ),
            ],
            html="tr",
        )
        for sid, f in mapped
    ]
    return El(
        "Table",
        [],
        [
            El("TableHeader", [], [head], html="thead"),
            El("TableBody", [], pairs, html="tbody"),
        ],
        html="table",
    )


def build_process_import(one, rows, labels, obj, pid, section):
    """The skeleton tree of process.import: (root, needs_items)."""
    table = mapping_table(one, rows, labels, obj)
    return El(
        "form",
        [("data-pattern", pid), ("class", "space-y-6")],
        [
            Note(
                "where the import is the whole page, the heading below is the page title: make it the h1 and keep the attribute"
            ),
            El(
                "h2",
                [
                    ("data-pattern-slot", "heading"),
                    ("class", "text-xl font-semibold"),
                ],
                [Text(section or obj)],
            ),
            Note(
                "optional slot step: the steps of the import as an indicator, where they span screens"
            ),
            El(
                "div",
                [("data-pattern-slot", "file")],
                [Note("the file input under its label, with the formats it takes")],
            ),
            Note(
                "optional slot setting: whether the first row names the columns, the row where the data starts, the character code, the delimiter"
            ),
            Note(
                "optional slot preview: the first rows of the file as they will be read"
            ),
            table,
            Note(
                "the first field above is the key: a row whose key is already stored is the record the next control decides about"
            ),
            El(
                "div",
                [("data-pattern-slot", "existing")],
                [
                    Note(
                        "what happens to a record whose key is already stored: left as it is, or updated; as a labelled choice"
                    )
                ],
            ),
            Note(
                "optional slot on-error: whether a row in error is skipped or stops the import"
            ),
            El(
                "Button",
                [("data-pattern-slot", "run"), ("type", "submit")],
                [Note("the importing word (インポート, 読み込む)")],
                html="button",
            ),
            Note(
                "optional slots after the run: result (the rows read, added, updated and in error), error (per row in error: its number, the field and the reason)"
            ),
        ],
    ), False
