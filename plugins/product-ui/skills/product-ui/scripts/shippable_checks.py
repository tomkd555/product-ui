"""The ST checks on the strings of one file and on a DOM dump."""

import json
from pathlib import Path

from shippable_css import (
    Cascade,
    css_blocks,
    print_only,
    script_segments,
    stylesheets,
)
from shippable_patterns import (
    CONSTRAINT,
    CSS_COMMENT,
    EMPTY_STATE,
    EN_POSITION,
    FONT_SIZE_DECL,
    HELPER_CLASS,
    HELPER_PROPS,
    HIDDEN_SOURCES,
    JA_INSTRUCTION,
    JA_POSITION,
    LABEL_PROPS,
    LABEL_TAG,
    LANDING_SURFACES,
    LATIN_MAX_RUN,
    LATIN_MIN_PX,
    MIN_PX,
    ST1,
    ST3_EN,
    ST3_JA,
    ST3_MAX_CHARS,
    ST3_SKIP_SOURCES,
    ST4_OVERLAP,
    ST4_WINDOW,
    ST5_EN,
    ST5_JA,
    ST6_EN,
    ST6_EN_NEXT,
    ST6_FIRST,
    ST6_IMPERATIVE,
    ST6_NEXT,
    ST8,
    WIZARD,
)
from shippable_sizes import SizeWalker, report_small_run
from shippable_text import (
    HAS_WORD,
    TEXT_NODE,
    blank,
    collapse,
    defends_method,
    is_landing,
    line_of,
    literal_size,
    overlap,
    px_of,
    segments,
    strip_hidden,
    visible_length,
)
from visibility import rendered  # the test check_render.py R7 shares


def check_script(path, raw, rep, surface=None, segs=None):
    """ST1-ST6, ST8 and ST9 over the strings of a .ts, .js, .mjs or catalog file."""
    if segs is None:
        segs = script_segments(raw, path)
    landing = surface in LANDING_SURFACES if surface else is_landing(path)
    check_segments(path, raw, segs, rep, landing)
    check_helper_text(path, "", segs, rep)
    check_tutorial(path, "", segs, rep)


def check_file(path, raw, rep, surface=None, theme=None, extra_css=()):
    body = strip_hidden(raw)
    segs = segments(body)
    landing = surface in LANDING_SURFACES if surface else is_landing(path)
    check_segments(path, body, segs, rep, landing)
    check_helper_text(path, body, segs, rep)
    check_tutorial(path, body, segs, rep)

    sheets = stylesheets(path, raw, theme, extra_css)
    cascade = Cascade()
    for text, _, _ in sheets:
        cascade.read(text)
    check_size(path, body, rep, cascade)
    for text, offset, own in sheets:
        if own:
            check_declared_sizes(path, text, rep, offset)


def check_segments(path, body, segs, rep, landing):
    """ST1, ST2, ST3, ST5, ST8 and ST9 on each string; body is the context ST3 and ST9 read."""
    visible = sorted(
        (seg for seg in segs if seg.source not in HIDDEN_SOURCES),
        key=lambda seg: seg.start,
    )
    after_heading = {
        id(later) for earlier, later in zip(visible, visible[1:]) if earlier.heading
    }
    for seg in segs:
        described = False

        # ST1 - the screen describing itself.
        if any(pattern.search(seg.text) for pattern in ST1):
            described = True
            rep.add(
                "ERROR",
                "ST1",
                path,
                seg.line,
                seg.text,
                "the screen introduces itself to the reader already on it",
            )

        # ST2 - an instruction that points at the layout.
        if (JA_POSITION.search(seg.text) and JA_INSTRUCTION.search(seg.text)) or any(
            pattern.search(seg.text) for pattern in EN_POSITION
        ):
            rep.add(
                "ERROR",
                "ST2",
                path,
                seg.line,
                seg.text,
                "the copy points at where another element sits",
            )

        # ST3 - the capability explainer.
        if (
            not described
            and not landing
            and id(seg) in after_heading
            and not seg.heading
            and seg.source not in ST3_SKIP_SOURCES
            and visible_length(seg.text) <= ST3_MAX_CHARS
            and seg.text.count("。") <= 1
            and seg.text.count(".") <= 1
            and (ST3_JA.search(seg.text) or ST3_EN.search(seg.text))
            and not EMPTY_STATE.search(body[max(0, seg.start - 200) : seg.start + 200])
        ):
            rep.add(
                "WARN",
                "ST3",
                path,
                seg.line,
                seg.text,
                "a sentence stating what the screen can do is the subtitle under a heading, where the data belongs",
            )

        check_legend_and_filler(seg, rep, path, body)


def check_legend_and_filler(seg, rep, path, body):
    """ST5, ST9 and ST8 on one string."""
    # ST5 - a legend for the self-evident.
    if ST5_JA.search(seg.text) or ST5_EN.search(seg.text):
        rep.add(
            "WARN",
            "ST5",
            path,
            seg.line,
            seg.text,
            "a legend explains an encoding the element already carries",
        )

    # ST9 - a note defending the method.
    if defends_method(seg.text, seg.notice) and not EMPTY_STATE.search(
        body[max(0, seg.start - 200) : seg.start + 200]
    ):
        rep.add(
            "WARN",
            "ST9",
            path,
            seg.line,
            seg.text,
            "the note says what was not done, or explains the test; the screen does not defend its numbers",
        )

    # ST8 - placeholder filler.
    if ST8.search(seg.text):
        rep.add(
            "ERROR",
            "ST8",
            path,
            seg.line,
            seg.text,
            "filler text reached the screen",
        )


def check_helper_text(path, body, segs, rep):
    """ST4 - helper text restating its label."""
    labels = [
        (match.start(), match.group("text").strip())
        for match in LABEL_TAG.finditer(body)
    ]
    labels += [(seg.start, seg.text) for seg in segs if seg.source in LABEL_PROPS]

    helpers = [
        (seg.start, seg.line, seg.text) for seg in segs if seg.source in HELPER_PROPS
    ]
    helpers += [
        (match.start(), line_of(body, match.start()), match.group("text").strip())
        for match in HELPER_CLASS.finditer(body)
    ]

    labels = [one for one in labels if HAS_WORD.search(one[1])]
    for start, line, text in helpers:
        if CONSTRAINT.search(text) or not HAS_WORD.search(text):
            continue
        near = [
            (abs(start - pos), label)
            for pos, label in labels
            if abs(start - pos) <= ST4_WINDOW
        ]
        if not near:
            continue
        _, label = min(near, key=lambda pair: pair[0])
        if overlap(label, text) >= ST4_OVERLAP:
            rep.add(
                "WARN",
                "ST4",
                path,
                line,
                text,
                f"helper text restates the label {label!r} and carries no constraint",
            )


def check_tutorial(path, body, segs, rep):
    """ST6 - inline tutorial prose, judged over the whole file."""
    if WIZARD.search(TEXT_NODE.sub("><", body)):
        return
    visible = " ".join(seg.text for seg in segs)
    japanese = (
        ST6_FIRST.search(visible)
        and ST6_IMPERATIVE.search(visible)
        and ST6_NEXT.search(visible)
    )
    english = ST6_EN.search(visible) and ST6_EN_NEXT.search(visible)
    if not (japanese or english):
        return
    hit = next(
        (seg for seg in segs if ST6_FIRST.search(seg.text) or ST6_EN.search(seg.text)),
        None,
    )
    rep.add(
        "WARN",
        "ST6",
        path,
        hit.line if hit else 1,
        hit.text if hit else "",
        "a step-by-step sequence is baked into the layout, outside any wizard",
    )


def check_size(path, body, rep, cascade):
    """ST7 - every visible run at the size the cascade actually gives it."""
    walker = SizeWalker(
        cascade,
        lambda text, frame, line: report_small_run(
            rep, path, line, text, frame["size"], frame["source"]
        ),
        vue=Path(path).suffix.lower() == ".vue",
    )
    walker.feed(body)
    walker.close()


def check_declared_sizes(path, css, rep, line_offset=0):
    """ST10 - a size below the minimum written into a stylesheet, wherever it lands.

    Runs over a .css file the scan collected and over a <style> block in a scanned
    file. A sheet reached only through a <link> is reported when it is itself scanned,
    so one declaration is never reported once per page that links it.
    """
    css = CSS_COMMENT.sub(blank, css)
    for preludes, decls, offset in css_blocks(css):
        if any(print_only(prelude) for prelude in preludes):
            continue
        selector = preludes[-1] if preludes else ""
        if not selector or selector.startswith("@"):
            continue
        for match in FONT_SIZE_DECL.finditer(decls):
            value = match.group(1).strip()
            size = literal_size(value)
            if size is None or size >= MIN_PX:
                continue
            line = line_offset + line_of(css, offset + match.start())
            declaration = f"{selector} {{ font-size: {value} }}"
            if size < LATIN_MIN_PX:
                rep.add(
                    "ERROR",
                    "ST10",
                    path,
                    line,
                    declaration,
                    f"{selector} declares {size:g}px, which no screen has a reader for",
                )
            else:
                rep.add(
                    "WARN",
                    "ST10",
                    path,
                    line,
                    declaration,
                    f"{selector} declares {size:g}px, which holds only where every "
                    f"element it reaches is a Latin-only run of at most "
                    f"{LATIN_MAX_RUN} characters",
                )


def check_dump(path, rep):
    """ST7 over a cdp.js dump: the size the browser actually gave each run that is drawn."""
    doc = json.loads(Path(path).read_text(encoding="utf-8"))
    for index, entry in enumerate(doc.get("text") or [], start=1):
        text = collapse(entry.get("text") or "")
        rect = entry.get("rect") or {}
        size = px_of(entry.get("fontSize"))
        if (
            not text
            or not rect.get("w")
            or not rect.get("h")
            or size is None
            or not rendered(entry, doc)
        ):
            continue
        # A dump has no lines, so the finding points at the entry that carried the run.
        report_small_run(rep, path, index, text, size, "rendered")
