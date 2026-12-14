"""The skeletons of the approval, collection, record and task patterns."""

from scaffold_tree import (
    Cond,
    El,
    Expr,
    Field,
    Loop,
    Note,
    Text,
    badge,
    empty_state,
    fields_of,
    slot,
)


def build_approval_request(pid, labels):
    """The skeleton tree of approval.request: (root, needs_items)."""
    return El(
        "section",
        [("data-pattern", pid), ("class", "space-y-4")],
        [
            Note(
                "optional slot heading: %s, as an h2 where the page holds other sections"
                % labels["heading"]
            ),
            El(
                "ol",
                [("data-pattern-slot", "route"), ("class", "space-y-2")],
                [
                    Note(
                        "the steps of the route in order: who handles each, its state and when it was handled; the current step is marked"
                    )
                ],
            ),
            El(
                "div",
                [("data-pattern-slot", "comment")],
                [Note("a labelled textarea for the approver's comment")],
            ),
            El(
                "div",
                [("class", "flex flex-wrap gap-2")],
                [
                    El(
                        "Button",
                        [("data-pattern-slot", "approve"), ("type", "button")],
                        [Text(labels["approve"])],
                        html="button",
                    ),
                    El(
                        "Button",
                        [
                            ("data-pattern-slot", "reject"),
                            ("type", "button"),
                            ("variant", "outline"),
                        ],
                        [Text(labels["reject"])],
                        html="button",
                    ),
                    Note(
                        "optional slot send-back: %s, with the step it returns to where the route allows a choice"
                        % labels["send_back"]
                    ),
                    Note(
                        "optional slot other: 保留 and 委任 where the product has them, two at most"
                    ),
                ],
            ),
            Note(
                "optional slot withdraw: %s, on the applicant's view while the next approver has not handled the request"
                % labels["withdraw"]
            ),
            Note(
                "the words follow the product (否認, 差戻し, 引戻し, 回収): one word each, settled in voice.terms"
            ),
        ],
    ), False


def build_collection_row_resource(one, rows, pid):
    """The skeleton tree of collection.row.resource: (root, needs_items)."""
    parts = []
    if one("media"):
        parts.append(
            slot(
                "media",
                one("media"),
                "div",
                "size-12 shrink-0 rounded-md bg-muted",
                children=[],
            )
        )
    parts.append(slot("name", one("name"), cls="font-semibold"))
    parts += [
        slot("info", f, cls="text-muted-foreground") for f in fields_of(rows, "info")
    ]
    if one("trailing"):
        parts.append(
            El("span", [("class", "ml-auto")], [badge(one("trailing"), "trailing")])
        )
    item = El(
        "li",
        [("data-pattern", pid)],
        [
            El(
                "a",
                [
                    ("href", Expr("href(item)", "#")),
                    ("class", "flex flex-wrap items-baseline gap-x-4 gap-y-1 py-3"),
                ],
                parts,
            )
        ],
    )
    return El("ul", [("class", "divide-y divide-border")], [Loop(item)]), True


def build_collection_table_index(one, rows, pid, obj):
    """The skeleton tree of collection.table.index: (root, needs_items)."""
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
                    [El("a", [("href", Expr("href(item)", "#"))], [Field(f)])],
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
        "section",
        [("data-pattern", pid), ("class", "space-y-4")],
        [
            Note(
                "where this collection is the whole page, the heading below is the page title: make it the h1 and keep the attribute"
            ),
            El(
                "h2",
                [
                    ("data-pattern-slot", "heading"),
                    ("class", "text-xl font-semibold"),
                ],
                [Text(obj)],
            ),
            Note("optional slots, in this order: actions (3 at most), filter, count"),
            Cond(
                empty_state(obj),
                El(
                    "Table",
                    [],
                    [El("TableHeader", [], [head], html="thead"), body],
                    html="table",
                ),
            ),
            Note(
                "align number columns to the end with tabular-nums; optional slots: row-action (3 at most), pagination (past 50 rows)"
            ),
            Note(
                "the name is a link where the build holds the record's single view, and plain text for a sub object or a view outside the build"
            ),
        ],
    ), True


def build_record_header(rows, one, pid):
    """The skeleton tree of record.header: (root, needs_items)."""
    keys = fields_of(rows, "key-fields")
    title = El(
        "div",
        [("class", "flex flex-wrap items-center gap-3")],
        [slot("title", one("title"), "h1", "text-2xl font-semibold")]
        + ([badge(one("status"), "status")] if one("status") else []),
    )
    kids = [
        Note(
            "optional slot back: a link whose text is the title of the page it returns to"
        ),
        title,
    ]
    if fields_of(rows, "rating"):
        kids.append(
            El(
                "p",
                [("class", "flex gap-2 text-sm")],
                [slot("rating", f) for f in fields_of(rows, "rating")],
            )
        )
    if one("price"):
        kids.append(slot("price", one("price"), "p", "text-2xl font-bold tabular-nums"))
    kids += [slot("offer", f, "p", "text-sm") for f in fields_of(rows, "offer")]
    if keys:
        kids.append(
            El(
                "dl",
                [("class", "flex flex-wrap gap-x-8 gap-y-2")],
                [
                    El(
                        "div",
                        [],
                        [
                            El(
                                "dt",
                                [("class", "text-sm text-muted-foreground")],
                                [Text(k)],
                            ),
                            slot("key-fields", k, "dd"),
                        ],
                    )
                    for k in keys
                ],
            )
        )
    kids.append(
        Note(
            "optional slots: primary-action (one, verb + noun) and secondary-actions, in the title's row on a "
            "work tool's record and under the price on a product page; pagination"
        )
    )
    return El("header", [("data-pattern", pid), ("class", "space-y-3")], kids), False


def build_record_body_two_column(pid):
    """The skeleton tree of record.body.two-column: (root, needs_items)."""
    return El(
        "div",
        [("data-pattern", pid), ("class", "grid gap-8 lg:grid-cols-3")],
        [
            El(
                "div",
                [
                    ("data-pattern-slot", "primary"),
                    ("class", "space-y-8 lg:col-span-2"),
                ],
                [Note("the sections that define the object, most important first")],
            ),
            El(
                "aside",
                [("data-pattern-slot", "secondary"), ("class", "space-y-8")],
                [Note("optional: status, metadata, summaries")],
            ),
        ],
    ), False


def build_record_summary_list(pid, rows):
    """The skeleton tree of record.summary-list: (root, needs_items)."""
    return El(
        "dl",
        [("data-pattern", pid), ("class", "divide-y divide-border")],
        [
            El(
                "div",
                [("class", "flex gap-4 py-3")],
                [
                    El(
                        "dt",
                        [
                            ("data-pattern-slot", "key"),
                            ("class", "w-32 shrink-0 text-muted-foreground"),
                        ],
                        [Text(f)],
                    ),
                    slot("value", f, "dd", "min-w-0 flex-1"),
                ],
            )
            for f in fields_of(rows, "value")
        ],
    ), False


def build_record_activity(pid):
    """The skeleton tree of record.activity: (root, needs_items)."""
    entry = El(
        "li",
        [("class", "space-y-1 py-3")],
        [
            El(
                "p",
                [("class", "flex flex-wrap gap-x-3 text-sm text-muted-foreground")],
                [
                    El(
                        "a",
                        [
                            ("data-pattern-slot", "actor"),
                            ("href", Expr("href(item)", "#")),
                        ],
                        [
                            Note(
                                "who acted; a span where the build holds no view of the person"
                            )
                        ],
                    ),
                    El(
                        "time",
                        [("data-pattern-slot", "time")],
                        [
                            Note(
                                "when: a relative phrase with the full time in title, or a date and time"
                            )
                        ],
                    ),
                ],
            ),
            El(
                "p",
                [("data-pattern-slot", "event")],
                [Note("what happened; a change names the property and both values")],
            ),
            Note("optional slot body: the text of a comment"),
        ],
    )
    return El(
        "section",
        [("data-pattern", pid), ("class", "space-y-3")],
        [
            Note(
                "optional slot heading: 履歴 or the object's own word, as an h2 where the page holds other sections"
            ),
            El("ol", [("class", "divide-y divide-border")], [Loop(entry)]),
        ],
    ), True


def build_task_list(pid, one):
    """The skeleton tree of task.list: (root, needs_items)."""
    item = El(
        "li",
        [
            ("data-pattern", pid),
            ("class", "flex items-baseline justify-between gap-4 py-3"),
        ],
        [
            El(
                "a",
                [
                    ("data-pattern-slot", "task"),
                    ("data-pattern-field", one("task")),
                    ("href", Expr("href(item)", "#")),
                ],
                [Field(one("task"))],
            ),
            Note("optional slot hint: one sentence, only with evidence"),
            badge(one("status"), "status"),
        ],
    )
    return El("ol", [("class", "divide-y divide-border")], [Loop(item)]), True
