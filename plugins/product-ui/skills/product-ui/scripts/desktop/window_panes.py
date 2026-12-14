"""The rows of `## Window` and its panes."""

from command_brief import (
    DOCUMENT_MINIMUM,
    FIXED_HEIGHTS,
    NONE_WORDS,
    PANE,
    SIZE,
    WINDOW_DEFAULTS,
    CommandSetError,
    read_window,
)
from command_rows import status_items


def window_rows(lines, name, zoom):
    """[(item, value)] of `## Window` as it stands after resolve: the author's rows in the order of the reference."""
    given = read_window(lines)
    known = {item for item, _ in WINDOW_DEFAULTS} | {item for item, _ in FIXED_HEIGHTS}
    by_item = dict(given)
    out = []
    for item, default in WINDOW_DEFAULTS:
        if item == "title":
            default = f"{{file}} - {name or '{product}'}"
        if item == "status bar":
            default = "none / ズーム" if zoom else "none"
        out.append((item, by_item.get(item) or default))
    out += [(item, value) for item, value in given if item not in known]
    out += [(item, str(px)) for item, px in FIXED_HEIGHTS]
    return out


def parse_pane(value, item):
    if value.strip() in NONE_WORDS:
        return None
    m = PANE.match(value.strip())
    if not m:
        raise CommandSetError(
            f"`## Window` row `{item}`: write `<title> <width> <min>-<max> <open|closed>`, or none"
        )
    lo, hi, width = int(m.group("min")), int(m.group("max")), int(m.group("width"))
    if not lo <= width <= hi:
        raise CommandSetError(
            f"`## Window` row `{item}`: the width {width} lies outside {lo}-{hi}"
        )
    return {
        "title": m.group("title"),
        "width": width,
        "min": lo,
        "max": hi,
        "open": m.group("state") == "open",
    }


def parse_window(rows):
    """The window as a dict from the (item, value) rows."""
    by_item = dict(rows)
    defaults = dict(WINDOW_DEFAULTS)
    out = {}
    for key, item in (("size", "size"), ("minimum", "minimum")):
        m = SIZE.match(by_item.get(item) or defaults[item])
        if not m:
            raise CommandSetError(
                f"`## Window` row `{item}`: write `<width>x<height>`, not `{by_item.get(item)}`"
            )
        out[key] = {"width": int(m.group("w")), "height": int(m.group("h"))}
    if (
        out["minimum"]["width"] > out["size"]["width"]
        or out["minimum"]["height"] > out["size"]["height"]
    ):
        raise CommandSetError("`## Window`: the minimum size is larger than the size")
    out["title"] = by_item.get("title") or "{file}"
    out["leftPane"] = parse_pane(by_item.get("left pane", "none"), "left pane")
    out["rightPane"] = parse_pane(by_item.get("right pane", "none"), "right pane")
    m = DOCUMENT_MINIMUM.search(by_item.get("document", ""))
    out["documentMinWidth"] = int(m.group("px")) if m else 200
    left, right = status_items(by_item.get("status bar", ""))
    out["statusBar"] = {"left": left, "right": right}
    out["heights"] = {"titleRow": 48, "tabRow": 36, "commandArea": 112, "statusBar": 28}
    for key, item in (
        ("titleRow", "title row height"),
        ("tabRow", "tab row height"),
        ("commandArea", "command area height"),
        ("statusBar", "status bar height"),
    ):
        if item in by_item:
            out["heights"][key] = int(by_item[item])
    return out
