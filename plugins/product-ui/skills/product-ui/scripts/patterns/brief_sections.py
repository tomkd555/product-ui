"""Reading the sections, the Objects table and the screens of ui-brief.md, and the slot rows each kind of slot takes."""

import re

import conventions

SECTION_HEAD = re.compile(r"^## (?P<name>.+?)\s*$")


BLOCK_HEAD = re.compile(r"^### (?P<name>.+?)\s*$")


JOB_LINE = re.compile(r"^\s*-\s*Job class:\s*`?(?P<job>[a-z]+)`?", re.IGNORECASE)


SECTIONS_LINE = re.compile(r"^(?P<indent>\s*)-\s*Sections:")


SECTION_ITEM = re.compile(r"^(?P<indent>\s+)-\s*(?P<name>[^:]+?):\s*(?P<body>.+?)\s*$")


TAG = re.compile(r"^(?P<name>.+?)\s*\[(?P<tag>price|rating|variations|offer)\]$")


NONE = {"", "none", "-", "—", "なし"}


OBJECT_CONTENT = {
    "records",
    "record-header",
    "record-detail",
    "record-fields",
    "items",
    "products",
    "tasks",
    "slip",
    "master",
    "closing",
    "import",
    "approval",
}


OBJECT_SOURCES = (
    "Identifier",
    "Status",
    "Image",
    "Key property",
)  # how a Slots row names a value of an object


CONVENTION_REF = re.compile(r"^(?P<item>[a-z_.]+)(?:\[(?P<index>\d+)\])?$")


SLOTS_INTRO = (
    "Written by `scripts/patterns/resolve.py` from the `- Sections:` lines and the `## Objects` table. "
    "Change those and run it again; an edit here is overwritten."
)


class Stop(Exception):
    """A section the brief does not settle."""


def split_sections(lines):
    """[(name, start, end)] for each `## ` section; end is exclusive."""
    heads = [
        (i, SECTION_HEAD.match(line).group("name"))
        for i, line in enumerate(lines)
        if SECTION_HEAD.match(line)
    ]
    out = []
    for n, (start, name) in enumerate(heads):
        end = heads[n + 1][0] if n + 1 < len(heads) else len(lines)
        out.append((name, start, end))
    return out


def find_section(lines, title):
    for name, start, end in split_sections(lines):
        if name.strip().lower() == title.lower():
            return start, end
    return None


def table_rows(lines):
    """The data rows of the first Markdown table in lines, as lists of cells."""
    rows, seen_rule = [], False
    for line in lines:
        s = line.strip()
        if not s.startswith("|"):
            if rows or seen_rule:
                break
            continue
        cells = [c.strip() for c in s.strip("|").split("|")]
        if all(re.fullmatch(r":?-{3,}:?", c) for c in cells if c):
            seen_rule = True
            continue
        if seen_rule:
            rows.append(cells)
    return rows


def read_objects(lines):
    found = find_section(lines, "Objects")
    if not found:
        return {}
    objects = {}
    for cells in table_rows(lines[found[0] + 1 : found[1]]):
        if len(cells) < 5 or cells[0] in NONE or cells[0].startswith("{{"):
            continue
        props, tagged, ranked = [], {}, []
        for raw in [p.strip() for p in re.split(r"[,、]", cells[4]) if p.strip()]:
            m = TAG.match(raw)
            if m:
                tagged.setdefault(m.group("tag"), []).append(m.group("name").strip())
                ranked.append((m.group("name").strip(), m.group("tag")))
            else:
                props.append(raw)
                ranked.append((raw, None))
        objects[cells[0]] = {
            "identifier": None if cells[1] in NONE else cells[1],
            "status": None if cells[2] in NONE else cells[2],
            "image": None if cells[3] in NONE else cells[3],
            "properties": props,
            "tagged": tagged,
            "ranked": ranked,
        }
    return objects


def parse_body(body):
    fields = {}
    for part in [p.strip() for p in body.split(";") if p.strip()]:
        key, _, value = part.partition(" ")
        fields[key.strip().lower()] = value.strip()
    return fields


def yes_no(value, key, where):
    if value is None or value == "":
        return None
    if value.lower() in ("yes", "true", "はい"):
        return True
    if value.lower() in ("no", "false", "いいえ"):
        return False
    raise Stop(f"{where}: `{key}` is yes or no, not `{value}`")


def names(value):
    """The names of a comma-separated section key (`totals 小計, 消費税, 合計`)."""
    return [p.strip() for p in re.split(r"[,、]", value or "") if p.strip()]


def groups(value):
    """[(group name, [property])] of a `groups` key: `得意先情報=コード, フリガナ / 住所情報=郵便番号, 住所`."""
    out = []
    for part in [p.strip() for p in re.split(r"\s+/\s+", value or "") if p.strip()]:
        name, _, props = part.partition("=")
        out.append((name.strip(), names(props)))
    return out


def key_names(fields, key):
    """The entries a section's key lists; a `groups` key lists its group names."""
    if key == "groups":
        return [name for name, _ in groups(fields.get(key))]
    return names(fields.get(key))


def read_blocks(lines):
    """Each Composition block: its screen name, job class and section lines (with line numbers)."""
    found = find_section(lines, "Composition")
    if not found:
        return []
    start, end = found
    heads = [i for i in range(start + 1, end) if BLOCK_HEAD.match(lines[i])]
    spans = [
        (h, heads[n + 1] if n + 1 < len(heads) else end) for n, h in enumerate(heads)
    ] or [(start, end)]
    blocks = []
    for b_start, b_end in spans:
        name = (
            BLOCK_HEAD.match(lines[b_start]).group("name")
            if b_start != start
            else "(screen)"
        )
        job, sections, in_sections = None, [], None
        for i in range(b_start + 1, b_end):
            line = lines[i]
            m = JOB_LINE.match(line)
            if m:
                job = m.group("job").lower()
            m = SECTIONS_LINE.match(line)
            if m:
                in_sections = len(m.group("indent"))
                continue
            if in_sections is not None:
                item = SECTION_ITEM.match(line)
                if (
                    item
                    and len(item.group("indent")) > in_sections
                    and not item.group("name").startswith("{{")
                ):
                    sections.append(
                        {
                            "line": i,
                            "indent": item.group("indent"),
                            "name": item.group("name").strip(),
                            "fields": parse_body(item.group("body")),
                        }
                    )
                    continue
                if line.strip():
                    in_sections = None
        blocks.append({"screen": name, "job": job, "sections": sections})
    return blocks


HEADER_KEYS = (
    4  # key fields of a record's header on a screen that also lists the record's fields
)


def key_rows(slot, fields, where, pattern):
    """The rows of a slot filled from a section key."""
    sid = slot["id"]
    rows = []
    key = slot["from_key"]
    listed = key_names(fields, key)
    low, high = (
        slot.get("min", 1 if slot.get("required") else 0),
        slot.get("max", 1),
    )
    if len(listed) < low or (high is not None and len(listed) > high):
        raise Stop(
            f"{where}: `{key}` lists {len(listed)} name(s), and `{sid}` of `{pattern['id']}` takes "
            f"{low} to {high if high is not None else 'any number'}; write `{key} <name>, <name>` in the section's line"
        )
    rows += [(sid, name, f"section key `{key}`") for name in listed]
    return rows


def convention_rows(slot, values, where):
    """The rows of a slot filled from a Conventions item."""
    sid = slot["id"]
    rows = []
    ref = CONVENTION_REF.match(slot["from_convention"])
    item, value = ref.group("item"), values.get(ref.group("item"))
    if ref.group("index") is not None and isinstance(value, list):
        value = value[int(ref.group("index"))]
    if item == "keys.function":
        shown = [f"{k['key']} {k['label']}" for k in value or []]
        if not shown and slot.get("required"):
            raise Stop(
                f"{where}: the conventions show function keys (keys.display) and list none (keys.function)"
            )
    else:
        # Where a registration asks first, the dialog's operation is the registration; elsewhere it is the caller's.
        word = (
            values.get("words.save")
            if values.get("confirm.register") == "always"
            else None
        )
        if isinstance(value, str) and word and word != conventions.VOICE_TERMS:
            value = value.replace(conventions.OPERATION, word)
        shown = [] if value in (None, "none") else [str(value)]
    rows += [(sid, text, f"Conventions {item}") for text in shown]
    return rows


def other_object_rows(slot, others, where, pattern):
    """The rows of a slot filled from a second object, taken from that object's pool."""
    takes, sid = slot["takes"], slot["id"]
    rows = []
    other = others.get(slot["of"])
    if not other:
        raise Stop(
            f"{where}: pattern `{pattern['id']}` fills `{sid}` from the object of `{slot['of']}`; "
            f"name it with `{slot['of']} <object>` (a row of ## Objects)"
        )
    if takes == "identifier":
        if not other["obj"]["identifier"]:
            raise Stop(
                f"{where}: object `{other['name']}` has no Identifier in ## Objects"
            )
        rows.append((sid, other["obj"]["identifier"], f"Identifier of {other['name']}"))
    elif takes == "property":
        low, high = (
            slot.get("min", 1 if slot.get("required") else 0),
            slot.get("max", 1),
        )
        take = other["pool"] if high is None else other["pool"][:high]
        if len(take) < low:
            raise Stop(
                f"{where}: `{sid}` needs {low} key propert{'y' if low == 1 else 'ies'} of `{other['name']}`; "
                f"## Objects ranks {len(other['pool'])}"
            )
        rows += [
            (
                sid,
                p,
                f"Key property {other['order'].index(p) + 1} of {other['name']}",
            )
            for p in take
        ]
        other["pool"] = other["pool"][len(take) :]
    return rows


def object_rows(slot, obj, media, where):
    """The rows of a slot filled from the section's object, other than its key properties."""
    takes, sid = slot["takes"], slot["id"]
    rows = []
    if takes == "identifier":
        if not obj["identifier"]:
            raise Stop(f"{where}: the object has no Identifier in ## Objects")
        rows.append((sid, obj["identifier"], "Identifier"))
    elif takes == "status":
        if obj["status"]:
            rows.append((sid, obj["status"], "Status"))
        elif slot.get("required"):
            raise Stop(f"{where}: `{sid}` needs the object's Status in ## Objects")
    elif takes == "image":
        if media is False and not slot.get("required"):
            return rows
        if obj["image"]:
            rows.append((sid, obj["image"], "Image"))
        elif slot.get("required"):
            raise Stop(
                f"{where}: `{sid}` needs the object's Image in ## Objects (a property, or `placeholder`)"
            )
    elif takes in ("price", "rating", "variations", "offer"):
        if takes in obj["tagged"]:
            for name in obj["tagged"][takes]:
                rows.append((sid, name, f"Key property [{takes}]"))
        elif slot.get("required"):
            raise Stop(
                f"{where}: `{sid}` needs a Key property tagged [{takes}] in ## Objects"
            )
    return rows
