"""The checks PT2, PT3 and PT5, and the run over one file."""

import library
from markup_scan import CONTROL_TAGS, owner
from pattern_scan import (
    LINK_TAGS,
    Markup,
    allowed_inner_patterns,
    check_slot_counts,
    check_slot_fields,
)


def check_slot_order(markup, pid, slots, order, free):
    """PT3 on the first slot that comes out of the pattern's order."""
    seen, last = [], -1
    for s in sorted(slots, key=lambda e: e["start"]):
        if s["slot"] in seen or s["slot"] not in order or s["slot"] in free:
            continue
        seen.append(s["slot"])
        pos = order.index(s["slot"])
        if pos < last:
            markup.report(
                "WARN",
                "PT3",
                s["start"],
                f"`{pid}` slot `{s['slot']}` comes after `{order[last]}`; "
                f"the pattern reads {', '.join(order)}",
            )
            break
        last = pos


def check_item_link(markup, root, pid, slots):
    # PT5: a link that wraps every slot of the item holds no other control.
    if slots:
        links = [
            e
            for e in markup.els
            if e["name"] in LINK_TAGS and root["start"] <= e["start"] < root["end"]
        ]
        for link in links:
            if all(link["start"] <= s["start"] < link["end"] for s in slots):
                inner = [
                    e
                    for e in markup.els
                    if e["name"] in CONTROL_TAGS
                    and e is not link
                    and link["open_end"] <= e["start"] < link["end"]
                ]
                if inner:
                    markup.report(
                        markup.hard,
                        "PT5",
                        inner[0]["start"],
                        f"`{pid}` is a link as a whole and holds another "
                        f"`<{inner[0]['name']}>`; move the control to the single view, or drop the whole-item link",
                    )
                break


def check_file(path, text, run):
    markup = Markup(path, text, run.rep, run.strict)
    allowed_inner = allowed_inner_patterns(run.planned, run.patterns)
    for root in markup.roots:
        pid = root["pattern"]
        run.used_ids.add(pid)
        if pid not in run.patterns:
            markup.report(
                markup.hard,
                "PT2",
                root["start"],
                f"data-pattern `{pid}` is not in the library (patterns/)",
            )
            continue
        if (
            run.planned is not None
            and pid not in run.planned
            and pid not in allowed_inner
        ):
            markup.report(
                markup.hard,
                "PT2",
                root["start"],
                f"`{pid}` is not the pattern of any section in the brief; "
                "add the section, or run resolve.py after changing it",
            )
        pattern = run.patterns[pid]
        slots = [e for e in markup.els if e["slot"] and owner(e, markup.roots) is root]
        order = library.slot_order(pattern)
        free = {spec["id"] for spec in pattern["slots"] if spec.get("order") == "any"}
        counts = check_slot_fields(markup, pid, slots, order, run)
        check_slot_counts(markup, root, pid, pattern, counts)
        check_slot_order(markup, pid, slots, order, free)
        check_item_link(markup, root, pid, slots)
