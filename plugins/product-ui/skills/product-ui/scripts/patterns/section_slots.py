"""The Slots rows of each section, and the brief rewritten with its patterns, slots and conventions."""

import command_set
import conventions
import library
from brief_sections import (
    HEADER_KEYS,
    OBJECT_CONTENT,
    SLOTS_INTRO,
    Stop,
    convention_rows,
    find_section,
    groups,
    key_rows,
    names,
    object_rows,
    other_object_rows,
    read_blocks,
    read_objects,
    yes_no,
)


def assign(pattern, obj, section, where):
    """The Slots table rows for one section: [(slot, shows, from)].

    Where the screen lists the record's fields (``section["fields_follow"]``), the header takes the first
    HEADER_KEYS properties and the list takes the others (``section["shown"]`` holds the header's); an object
    of HEADER_KEYS properties or fewer shows them all in the list.
    """
    rows = []
    # A tagged property fills the slot that takes its tag; in a pattern with no such slot it ranks with the others.
    own = {s["takes"] for s in pattern["slots"]}
    pool = (
        [name for name, tag in obj["ranked"] if tag is None or tag not in own]
        if obj
        else []
    )
    order = [name for name, _ in obj["ranked"]] if obj else []
    # A slot with `of` reads a second object (the lines of a slip), which keeps a pool of its own.
    others = {
        key: {
            "obj": other,
            "name": name,
            "pool": [n for n, _ in other["ranked"]],
            "order": [n for n, _ in other["ranked"]],
        }
        for key, (name, other) in (section.get("others") or {}).items()
    }
    fields, values = section.get("fields") or {}, section.get("conventions") or {}
    if pattern.get("kind") == "record-fields":
        pool = [p for p in pool if p not in section.get("shown", ())]
    if section.get("show"):
        unknown = [p for p in section["show"] if p not in order]
        if unknown:
            raise Stop(
                f"{where}: `show` names {', '.join(unknown)}, which the object's Key properties lack"
            )
        pool = [p for p in section["show"] if p in pool]
    header_cap = None
    if pattern.get("kind") == "record-header" and section.get("fields_follow"):
        header_cap = HEADER_KEYS if len(pool) > HEADER_KEYS else 0
    media = section.get("media")
    for slot in pattern["slots"]:
        takes, sid = slot["takes"], slot["id"]
        if slot.get("from_key"):
            rows += key_rows(slot, fields, where, pattern)
            continue
        if slot.get("from_convention"):
            rows += convention_rows(slot, values, where)
            continue
        if slot.get("of"):
            rows += other_object_rows(slot, others, where, pattern)
            continue
        if takes not in library.OBJECT_TAKES:
            if slot.get("label_of"):
                rows.append((sid, f"the label of each `{slot['label_of']}`", "Objects"))
            elif slot.get("required"):
                rows.append((sid, "(on the screen)", f"{takes}, written on the screen"))
            continue
        if not obj:
            raise Stop(
                f"{where}: pattern `{pattern['id']}` fills `{sid}` from an object; name one with `object`"
            )
        if takes != "property":
            rows += object_rows(slot, obj, media, where)
            continue
        low = slot.get("min", 1 if slot.get("required") else 0)
        high = slot.get("max", 1)
        if header_cap is not None:
            high = header_cap
        take = pool if high is None else pool[:high]
        if len(take) < low:
            raise Stop(
                f"{where}: `{sid}` needs {low} key propert{'y' if low == 1 else 'ies'}; ## Objects ranks {len(pool)}"
            )
        ranks = {p: order.index(p) + 1 for p in take}
        for p in take:
            rows.append((sid, p, f"Key property {ranks[p]}"))
        pool = pool[len(take) :]
    return rows


def check_listed(fields, key, allowed, where, what):
    unknown = [n for n in names(fields.get(key)) if n not in allowed]
    if unknown:
        raise Stop(f"{where}: `{key}` names {', '.join(unknown)}, which {what} lack")


def resolve(lines, index, patterns, conv=None):
    """(new lines, [result per section]); raises Stop on the first unresolved section.

    `conv` is what load_conventions returns; without it the conventions are this skill's own and the
    brief's `## Conventions` section is left as it stands.
    """
    values = (
        conv["values"]
        if conv
        else {r["item"]: r["value"] for r in conventions.defaults()}
    )
    objects = read_objects(lines)
    blocks = read_blocks(lines)
    if not any(b["sections"] for b in blocks):
        raise Stop(
            "no `- Sections:` list in the Composition section; write one per screen (references/patterns.md)"
        )
    out = list(lines)
    results = []
    for block in blocks:
        shown = {}
        listed = {
            s["fields"].get("object")
            for s in block["sections"]
            if s["fields"].get("content") == "record-fields"
        }
        for sec in block["sections"]:
            where = f"{block['screen']} / {sec['name']}"
            f = sec["fields"]
            content, media, row = decide_section(f, where, block, index)
            obj_name, obj = section_object(f, content, where, objects)
            pid = row.get("pattern")
            slot_rows = []
            others = other_objects(f, objects, where)
            section = {
                "media": media,
                "shown": shown.get(obj_name, ()),
                "fields_follow": obj_name in listed,
                "show": names(f.get("show")),
                "others": others,
                "fields": f,
                "conventions": values,
            }
            check_section_lists(obj, others, f, where, section, content)
            for extra in library.attached(
                index, {content}, {k for k in f if f[k]}, values
            ):
                results.append(
                    {
                        "screen": block["screen"],
                        "section": sec["name"],
                        "object": obj_name,
                        "pattern": extra["pattern"],
                        "say": None,
                        "slots": assign(
                            patterns[extra["pattern"]], obj, section, where
                        ),
                    }
                )
            if pid:
                slot_rows = assign(patterns[pid], obj, section, where)
                if patterns[pid].get("kind") == "record-header":
                    shown[obj_name] = [
                        s
                        for _, s, source in slot_rows
                        if source.startswith("Key property")
                    ]
            results.append(
                {
                    "screen": block["screen"],
                    "section": sec["name"],
                    "object": obj_name,
                    "pattern": pid,
                    "say": row.get("say"),
                    "slots": slot_rows,
                }
            )
            rewrite_section_line(f, out, sec, pid)
        attach_screen_patterns(patterns, index, block, values, results)
    out = write_conventions(write_slots(out, results), conv)
    if conv and conv.get("surface") == "desktop":
        try:
            out = command_set.apply(out, conv)
        except command_set.CommandSetError as exc:
            raise Stop(str(exc))
    return out, results


def decide_section(f, where, block, index):
    """The content, the media setting and the decision-table row of one section."""
    content = f.get("content")
    if content not in library.CONTENT:
        raise Stop(f"{where}: `content` is one of {', '.join(library.CONTENT)}")
    if block["job"] not in library.JOBS:
        raise Stop(
            f"{where}: the block's `- Job class:` is one of {', '.join(library.JOBS)}"
        )
    compare = yes_no(f.get("compare"), "compare", where)
    media = yes_no(f.get("media"), "media", where)
    rows, needs = library.decide(index, content, block["job"], compare)
    if not rows:
        if "compare" in needs:
            raise Stop(
                f"{where}: add `compare yes` when the reader compares these by property, "
                f"`compare no` when the reader finds one by name"
            )
        raise Stop(
            f"{where}: no row of patterns/index.json admits content {content}, job {block['job']}"
        )
    if len(rows) > 1:
        raise Stop(
            f"{where}: {len(rows)} rows of patterns/index.json admit it; run validate.py"
        )
    row = rows[0]
    return content, media, row


def section_object(f, content, where, objects):
    """The object the section names, and its row of ## Objects."""
    obj_name = f.get("object")
    obj = None
    if content in OBJECT_CONTENT:
        if not obj_name:
            raise Stop(
                f"{where}: name the object with `object <name>` (a row of ## Objects)"
            )
        if obj_name not in objects:
            raise Stop(f"{where}: object `{obj_name}` has no row in ## Objects")
        obj = objects[obj_name]
    return obj_name, obj


def other_objects(f, objects, where):
    """The second objects the section names with its of-keys."""
    others = {}
    for key in library.OF_KEYS:
        if f.get(key):
            if f[key] not in objects:
                raise Stop(f"{where}: `{key} {f[key]}` has no row in ## Objects")
            others[key] = (f[key], objects[f[key]])
    return others


def check_section_lists(obj, others, f, where, section, content):
    """Stop when a key of the section names a property its objects lack, or `groups` leaves out a shown property."""
    if obj:
        own = [n for n, _ in obj["ranked"]]
        line_props = [n for _, other in others.values() for n, _ in other["ranked"]]
        check_listed(
            f,
            "auto",
            line_props,
            where,
            "the Key properties of the `lines` object",
        )
        check_listed(
            f,
            "required",
            own
            + [obj["identifier"]]
            + line_props
            + [other["identifier"] for _, other in others.values()],
            where,
            "the objects of this section",
        )
        grouped = [p for _, props in groups(f.get("groups")) for p in props]
        check_listed(
            {"groups": ", ".join(grouped)},
            "groups",
            own,
            where,
            "the object's Key properties",
        )
        shows = section["show"] or own
        if grouped and content == "master" and [p for p in shows if p not in grouped]:
            raise Stop(
                f"{where}: `groups` leaves out {', '.join(p for p in shows if p not in grouped)}; "
                f"every Key property the section shows sits in one group"
            )


def rewrite_section_line(f, out, sec, pid):
    """Write the section's line back with its pattern."""
    keep = [f"{k} {v}" for k, v in f.items() if k != "pattern"]
    out[sec["line"]] = (
        f"{sec['indent']}- {sec['name']}: {'; '.join(keep + ['pattern ' + (pid or 'none')])}"
    )


def attach_screen_patterns(patterns, index, block, values, results):
    """Add the patterns a whole screen takes beside its sections' own to results."""
    # The patterns a whole screen takes beside its sections' own (patterns/index.json, attach).
    contents = {s["fields"].get("content") for s in block["sections"]}
    entry = next(
        (
            s["fields"].get("object")
            for s in block["sections"]
            if s["fields"].get("content") in ("slip", "master")
        ),
        None,
    )
    for extra in library.attached(index, contents, None, values):
        where = f"{block['screen']} / {library.SCREEN_SECTION}"
        results.append(
            {
                "screen": block["screen"],
                "section": library.SCREEN_SECTION,
                "object": entry,
                "pattern": extra["pattern"],
                "say": None,
                "slots": assign(
                    patterns[extra["pattern"]], None, {"conventions": values}, where
                ),
            }
        )


def write_conventions(lines, conv):
    """The brief with its `## Conventions` section brought up to date, after `## Slots`.

    Without a profile the section, where the brief has one, holds `none`; a brief without the section stays without it.
    """
    found = find_section(lines, "Conventions")
    if not conv or conv["rows"] is None:
        if not found:
            return lines
        return (
            lines[: found[0]] + conventions.table(None, None, None) + lines[found[1] :]
        )
    table = conventions.table(conv["profile"], conv["product"], conv["rows"])
    if found:
        return lines[: found[0]] + table + lines[found[1] :]
    slots = find_section(lines, "Slots")
    at = slots[1] if slots else len(lines)
    return lines[:at] + table + lines[at:]


def write_slots(lines, results):
    table = [
        "## Slots",
        "",
        SLOTS_INTRO,
        "",
        "| Screen | Section | Pattern | Slot | Shows | From |",
        "|---|---|---|---|---|---|",
    ]
    for r in results:
        if not r["pattern"]:
            table.append(
                f"| {r['screen']} | {r['section']} | none | — | — | {r['say']} |"
            )
            continue
        for slot, shows, source in r["slots"]:
            table.append(
                f"| {r['screen']} | {r['section']} | {r['pattern']} | {slot} | {shows} | {source} |"
            )
    table.append("")
    found = find_section(lines, "Slots")
    if found:
        return lines[: found[0]] + table + lines[found[1] :]
    comp = find_section(lines, "Composition")
    at = comp[1] if comp else len(lines)
    return lines[:at] + table + lines[at:]
