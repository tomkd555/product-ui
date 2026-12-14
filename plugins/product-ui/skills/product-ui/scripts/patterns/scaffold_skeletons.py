"""The skeleton tree builders of the patterns, and the table that picks one by pattern id."""

from scaffold_records import (
    build_approval_request,
    build_collection_row_resource,
    build_collection_table_index,
    build_record_activity,
    build_record_body_two_column,
    build_record_header,
    build_record_summary_list,
    build_task_list,
)
from scaffold_tree import (
    El,
    Expr,
    Field,
    Loop,
    Note,
    Text,
    badge,
    build_process_closing,
    build_process_import,
    empty_state,
    fields_of,
    slot,
)


def build_browse_card(one, rows, pid):
    """The skeleton tree of browse.card: (root, needs_items)."""
    head = [slot("title", one("title"), "CardTitle", html="h3")]
    if one("label"):
        head.append(badge(one("label"), "label"))
    kids = []
    if one("image"):
        kids.append(
            slot("image", one("image"), "div", "aspect-video bg-muted", children=[])
        )
    if one("price"):
        head.append(
            slot("price", one("price"), "p", "text-3xl font-semibold tabular-nums")
        )
    kids += [
        El("CardHeader", [], head, html="header"),
        El(
            "CardContent",
            [],
            [
                El(
                    "dl",
                    [("class", "space-y-1")],
                    [
                        El(
                            "div",
                            [("class", "flex gap-2")],
                            [
                                El(
                                    "dt",
                                    [("class", "text-muted-foreground")],
                                    [Text(f)],
                                ),
                                slot("content", f, "dd"),
                            ],
                        )
                        for f in fields_of(rows, "content")
                    ],
                )
            ],
            html="div",
        ),
        Note(
            "optional slot sub: links or up to two function buttons; none when the whole card is a link"
        ),
    ]
    return El(
        "div",
        [("class", "grid gap-6 sm:grid-cols-2 lg:grid-cols-3")],
        [Loop(El("Card", [("data-pattern", pid)], kids, html="article"))],
    ), True


def build_commerce_product_item(one, rows, pid):
    """The skeleton tree of commerce.product-item: (root, needs_items)."""
    kids = [
        slot(
            "image",
            one("image"),
            "div",
            "aspect-square rounded-md bg-muted",
            children=[],
        ),
        El(
            "h3",
            [("class", "line-clamp-2")],
            [
                El(
                    "a",
                    [
                        ("data-pattern-slot", "title"),
                        ("data-pattern-field", one("title")),
                        ("href", Expr("href(item)", "#")),
                    ],
                    [Field(one("title"))],
                )
            ],
        ),
        slot("price", one("price"), "p", "text-xl font-bold tabular-nums"),
    ]
    kids += [slot("offer", f, "p", "text-sm") for f in fields_of(rows, "offer")]
    kids.append(
        El(
            "p",
            [("class", "flex gap-2 text-sm")],
            [slot("rating", f) for f in fields_of(rows, "rating")],
        )
    )
    if one("variations"):
        kids.append(
            slot(
                "variations",
                one("variations"),
                "p",
                "text-sm text-muted-foreground",
            )
        )
    kids += [
        slot("attributes", f, "p", "text-sm") for f in fields_of(rows, "attributes")
    ]
    if one("status"):
        kids.append(badge(one("status"), "status"))
    return El(
        "div",
        [("class", "grid gap-6 sm:grid-cols-2 lg:grid-cols-4")],
        [Loop(El("article", [("data-pattern", pid), ("class", "space-y-2")], kids))],
    ), True


def build_measure_tile_kpi(pid):
    """The skeleton tree of measure.tile.kpi: (root, needs_items)."""
    return El(
        "div",
        [("data-pattern", pid), ("class", "space-y-1")],
        [
            El(
                "p",
                [
                    ("data-pattern-slot", "label"),
                    ("class", "text-sm text-muted-foreground"),
                ],
                [Note("the quantity, in the reader's words")],
            ),
            El(
                "p",
                [
                    ("data-pattern-slot", "value"),
                    ("class", "text-3xl font-semibold tabular-nums"),
                ],
                [Note("the value")],
            ),
            El(
                "p",
                [("data-pattern-slot", "comparison"), ("class", "text-sm")],
                [Note("one comparison: a target, the previous period or a rank")],
            ),
            Note("optional slot link: opens the records the figure counts"),
        ],
    ), False


def state_empty_skeleton(obj):
    return empty_state(obj or "{object}"), False


def status_badge_skeleton(one):
    return badge(one("label") or "{status}", "label"), False


# Each entry: the builder, then the names of the values `build` passes to it, in the builder's argument order; each builder returns (root, needs_items).
SKELETONS = {
    "process.closing": (
        build_process_closing,
        ("one", "rows", "section", "pid", "obj"),
    ),
    "process.import": (
        build_process_import,
        ("one", "rows", "labels", "obj", "pid", "section"),
    ),
    "approval.request": (build_approval_request, ("pid", "labels")),
    "collection.row.resource": (
        build_collection_row_resource,
        ("one", "rows", "pid"),
    ),
    "collection.table.index": (
        build_collection_table_index,
        ("one", "rows", "pid", "obj"),
    ),
    "record.header": (build_record_header, ("rows", "one", "pid")),
    "record.body.two-column": (build_record_body_two_column, ("pid",)),
    "record.summary-list": (build_record_summary_list, ("pid", "rows")),
    "record.activity": (build_record_activity, ("pid",)),
    "task.list": (build_task_list, ("pid", "one")),
    "browse.card": (build_browse_card, ("one", "rows", "pid")),
    "commerce.product-item": (build_commerce_product_item, ("one", "rows", "pid")),
    "measure.tile.kpi": (build_measure_tile_kpi, ("pid",)),
    "state.empty": (state_empty_skeleton, ("obj",)),
    "status.badge": (status_badge_skeleton, ("one",)),
}
