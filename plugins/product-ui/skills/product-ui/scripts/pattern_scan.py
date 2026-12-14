"""Reading markup and the brief's plan, and the slot checks PT1, PT4 and PT6."""

import os
import re
from dataclasses import dataclass, field
from typing import Optional

import library
import resolve
from markup_scan import (  # noqa: E402
    EXCLUDE_DIRS,
    EXCLUDE_FILE,
    MARKUP_EXT,
    line_of,
    scan,
)

LINK_TAGS = {"a", "Link", "NavLink", "RouterLink", "router-link", "NuxtLink"}


IGNORE = re.compile(
    r"product-ui:\s*ignore(?P<file>-file)?\s+(?P<id>PT\d+)(?P<reason>[^\n*]*?)\s*(?:-->|\*/|\}|$)",
    re.MULTILINE,
)


SHOWN_NONE = ("(on the screen)", "the label of each", "placeholder", "—")


TERNARY_ARM = re.compile(r"[\s()]*:[\s()]*\Z")


LINE_COMMENT = re.compile(r"(?m)^([ \t]*)//[^\n]*")


GAP_TAG = re.compile(r"</?[A-Za-z][^<>]*>|</?>")


class Report:
    def __init__(self):
        self.findings = []

    def add(self, severity, check_id, path, line, message):
        self.findings.append(
            {
                "severity": severity,
                "id": check_id,
                "file": path,
                "line": line,
                "message": message,
            }
        )

    @property
    def errors(self):
        return [f for f in self.findings if f["severity"] == "ERROR"]

    @property
    def warnings(self):
        return [f for f in self.findings if f["severity"] == "WARN"]


def suppressions(text, path, rep):
    lines, whole = {}, set()
    for m in IGNORE.finditer(text):
        line = line_of(text, m.start())
        if not m.group("reason").strip():
            rep.add(
                "WARN",
                "PT0",
                path,
                line,
                f"`product-ui: ignore{m.group('file') or ''} {m.group('id')}` without a reason silences nothing",
            )
            continue
        if m.group("file"):
            whole.add(m.group("id"))
        else:
            lines.setdefault(m.group("id"), set()).update({line, line + 1})
    return lines, whole


def find_brief(paths, explicit):
    if explicit:
        return explicit if os.path.isfile(explicit) else None
    start = os.path.abspath(paths[0])
    d = start if os.path.isdir(start) else os.path.dirname(start)
    for _ in range(4):
        if os.path.isfile(os.path.join(d, "tokens.json")):
            brief = os.path.join(d, "ui-brief.md")
            return brief if os.path.isfile(brief) else None
        parent = os.path.dirname(d)
        if parent == d:
            break
        d = parent
    return None


def read_plan(brief):
    """(pattern ids the brief resolved, {pattern id: set of fields its Slots rows show}, why the plan is unread)."""
    if not brief:
        return None, None, "no brief found"
    with open(brief, encoding="utf-8") as handle:
        lines = handle.read().split("\n")
    try:
        _, results = resolve.resolve(
            lines,
            library.load_index(),
            library.load_library(),
            resolve.load_conventions(brief),
        )
    except resolve.Stop as exc:
        return None, None, f"the brief cannot be resolved ({exc})"
    import brief_sections  # importing resolve put profiles/ on sys.path, which brief_sections needs

    planned, fields = set(), {}
    for r in results:
        if not r["pattern"]:
            continue
        planned.add(r["pattern"])
        for _, shows, source in r["slots"]:
            # A row whose value comes from the section's line or from the conventions names no property of an object.
            if not shows.startswith(SHOWN_NONE) and source.startswith(
                brief_sections.OBJECT_SOURCES
            ):
                fields.setdefault(r["pattern"], set()).add(shows)
    return planned, fields, None


def files_in(paths):
    out = []
    for p in paths:
        if os.path.isfile(p):
            if os.path.splitext(p)[1].lower() in MARKUP_EXT:
                out.append(p)
            continue
        for root, dirs, names in os.walk(p):
            dirs[:] = sorted(
                d for d in dirs if d not in EXCLUDE_DIRS and not d.startswith(".")
            )
            for n in sorted(names):
                if os.path.splitext(n)[
                    1
                ].lower() in MARKUP_EXT and not EXCLUDE_FILE.search(n):
                    out.append(os.path.join(root, n))
    return out


def between(text, els, start, end):
    """The source between two slots without the elements and the wrapper tags that lie there."""
    gap, last = [], start
    for e in sorted(
        (e for e in els if start <= e["start"] and e["end"] <= end),
        key=lambda e: e["start"],
    ):
        if e["start"] >= last:
            gap.append(text[last : e["start"]])
            last = e["end"]
    gap.append(text[last:end])
    return GAP_TAG.sub("", "".join(gap))


@dataclass
class Run:
    """What the checks of one run share: the library, the brief's plan, the findings and what the files used."""

    patterns: dict
    planned: Optional[set]
    plan_fields: Optional[dict]
    rep: Report
    strict: bool = False
    used_ids: set = field(default_factory=set)
    seen_fields: dict = field(default_factory=dict)


class Markup:
    """The elements of one file, and the findings it reports outside its suppressions."""

    def __init__(self, path, text, rep, strict):
        self.path, self.rep = path, rep
        self.lines_ok, self.file_ok = suppressions(text, path, rep)
        self.hard = "ERROR" if strict else "WARN"
        # A `//` comment on a line of its own inside a JSX tag may hold a quote; blank it for the scan, keeping every offset.
        self.text = LINE_COMMENT.sub(
            lambda m: m.group(1) + " " * (len(m.group(0)) - len(m.group(1))), text
        )
        self.els = scan(self.text)
        self.roots = [e for e in self.els if e["pattern"]]

    def report(self, severity, cid, index, message):
        line = line_of(self.text, index)
        if cid in self.file_ok or line in self.lines_ok.get(cid, set()):
            return
        self.rep.add(severity, cid, self.path, line, message)


def allowed_inner_patterns(planned, patterns):
    """The patterns that may stand inside the planned ones, and the feedback patterns every screen may hold."""
    allowed_inner = {
        u
        for pid in (planned or set())
        if pid in patterns
        for u in patterns[pid].get("uses", [])
    }
    # A confirmation or a message may stand on any screen, whether or not the brief's sections attach one.
    allowed_inner |= {
        row["pattern"]
        for row in library.load_index().get("attach", [])
        if "key" not in row and row["pattern"].startswith("feedback.")
    }
    return allowed_inner


def check_slot_fields(markup, pid, slots, order, run):
    """PT1 on unknown slots and PT6 on unplanned fields; return how many times each slot appears."""
    counts, previous = {}, {}
    for s in sorted(slots, key=lambda e: e["start"]):
        before = previous.get(s["slot"])
        previous[s["slot"]] = s
        # The two arms of one conditional render one slot: `cond ? <a slot /> : <b slot />`.
        if before is None or not TERNARY_ARM.match(
            between(markup.text, markup.els, before["end"], s["start"])
        ):
            counts[s["slot"]] = counts.get(s["slot"], 0) + 1
        if s["slot"] not in order:
            markup.report(
                markup.hard,
                "PT1",
                s["start"],
                f"`{pid}` has no slot `{s['slot']}`; its slots are {', '.join(order)}",
            )
        if s.get("field_dynamic"):
            run.seen_fields.setdefault(pid, set()).add("*")
        if s["field"]:
            run.seen_fields.setdefault(pid, set()).add(s["field"])
            if (
                run.plan_fields is not None
                and pid in run.plan_fields
                and s["field"] not in run.plan_fields[pid]
            ):
                markup.report(
                    "WARN",
                    "PT6",
                    s["start"],
                    f"slot `{s['slot']}` shows `{s['field']}`, which no Slots row of `{pid}` "
                    "assigns; change the Objects ranking or the section in the brief, and run resolve.py",
                )
    return counts


def check_slot_counts(markup, root, pid, pattern, counts):
    """PT1 on missing and too few slots, PT4 on too many."""
    for spec in pattern["slots"]:
        n = counts.get(spec["id"], 0)
        low = spec.get("min", 1 if spec.get("required") else 0)
        if spec.get("required") and n == 0:
            markup.report(
                markup.hard,
                "PT1",
                root["start"],
                f"`{pid}` is missing its required slot `{spec['id']}` ({spec['takes']})",
            )
        elif n and n < low:
            markup.report(
                markup.hard,
                "PT1",
                root["start"],
                f"`{pid}` slot `{spec['id']}` appears {n} time(s); it needs {low}",
            )
        high = spec.get("max", 1)
        if high is not None and n > high:
            markup.report(
                markup.hard,
                "PT4",
                root["start"],
                f"`{pid}` slot `{spec['id']}` appears {n} times; the pattern allows {high}",
            )
