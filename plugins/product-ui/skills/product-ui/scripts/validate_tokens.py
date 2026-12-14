#!/usr/bin/env python3
"""product-ui: deterministic (non-LLM) validation of tokens.json.

Standard library only. Checks the token set that Step 1 produces, before any
markup exists. The source of record for these rules is references/tokens-format.md;
change that file first when a rule changes.

Errors mean the token set does not hold together. Warnings mean it holds but
departs from what the skill recommends.

CLI:
    python validate_tokens.py <tokens.json> [--json]

Exit codes: 0 = PASS (no errors; warnings are allowed), 1 = FAIL (one or more errors).
"""

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "profiles"))
from tokens_colour import (  # noqa: E402
    check_color,
    check_motion,
    check_radius,
    check_scale,
    check_shadow,
    check_spacing,
)
from tokens_meta import (  # noqa: E402
    GENERICS,
    Report,
    check_logo,
    check_meta,
    check_profile,
    check_provenance,
    check_users,
    get,
)
from tokens_voice import check_voice  # noqa: E402

# Families a model reaches for when no choice has been made. See S2 in
# references/slop-checklist.md for the same list applied to generated markup.
FORBIDDEN_FAMILIES = {"space grotesk", "poppins", "montserrat", "geist", "geist sans"}


# T22: the Japanese faces, one list shared with render/check_render.py (R19).
with open(
    os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "..", "assets", "ja_families.json"
    ),
    encoding="utf-8",
) as _handle:
    JA_FAMILIES = tuple(json.load(_handle)["families"])


def check_typography(doc, rep):
    typo = get(doc, "typography")
    if not isinstance(typo, dict):
        rep.error("T1", "typography", "required field is missing")
        return

    slots = {k: v for k, v in typo.items() if k != "scale"}
    for required in ("display", "body"):
        if required not in slots:
            rep.error("T1", f"typography.{required}", "required slot is missing")

    if len(slots) > 2:
        rep.error(
            "T4", "typography", f"{len(slots)} font slots declared; two is the maximum"
        )

    families = []
    for key, slot in slots.items():
        family = slot.get("family") if isinstance(slot, dict) else None
        if not family:
            rep.error("T1", f"typography.{key}.family", "required field is missing")
            continue
        families.append(family)
        if any(c in family for c in "\"',"):
            rep.error(
                "T1",
                f"typography.{key}.family",
                f"{family!r} must be one bare family name; the template adds the quotes and the fallback",
            )
        leading = family.split(",")[0].strip().strip("'\"").lower()
        if leading in FORBIDDEN_FAMILIES:
            rep.warn(
                "T5",
                f"typography.{key}.family",
                f"{family!r} is a family a model reaches for by default; keep it when the product or its "
                "reference chose it, and say so in meta.provenance (references/tokens-format.md)",
            )

        generic = slot.get("generic")
        if generic is not None and generic not in GENERICS:
            rep.error(
                "T1",
                f"typography.{key}.generic",
                f"expected one of {', '.join(GENERICS)}, found {generic!r}",
            )

        check_family_ja(slot, rep, key, family, doc)

    if len(set(f.strip().lower() for f in families)) > 2:
        rep.error("T4", "typography", "three or more distinct families")

    check_scale(doc, rep)


def check_family_ja(slot, rep, key, family, doc):
    """T22 on the Japanese family of one slot."""
    family_ja = slot.get("family_ja")
    if family_ja is not None and (
        not isinstance(family_ja, str) or any(c in family_ja for c in "\"',")
    ):
        rep.error(
            "T1",
            f"typography.{key}.family_ja",
            f"{family_ja!r} must be one bare family name; the template adds the quotes",
        )
    elif get(doc, "voice.lang") == "ja" and not any(
        ja in name
        for name in (family.lower(), (family_ja or "").lower())
        for ja in JA_FAMILIES
    ):
        rep.warn(
            "T22",
            f"typography.{key}.family_ja",
            f"{family!r} has no Japanese glyphs and family_ja is missing or not a Japanese face; "
            "set family_ja (references/tokens-format.md)",
        )


def validate(doc):
    rep = Report()
    check_meta(doc, rep)
    check_provenance(doc, rep)
    check_logo(doc, rep)
    check_profile(doc, rep)
    check_users(doc, rep)
    check_voice(doc, rep)
    check_color(doc, rep)
    check_typography(doc, rep)
    check_spacing(doc, rep)
    check_radius(doc, rep)
    check_shadow(doc, rep)
    check_motion(doc, rep)
    return rep


def main():
    parser = argparse.ArgumentParser(description="Validate a product-ui tokens.json.")
    parser.add_argument("tokens", help="path to tokens.json")
    parser.add_argument(
        "--json", action="store_true", help="emit machine-readable output"
    )
    args = parser.parse_args()

    try:
        with open(args.tokens, encoding="utf-8") as handle:
            doc = json.load(handle)
    except FileNotFoundError:
        print(f"FAIL: no such file: {args.tokens}", file=sys.stderr)
        return 1
    except json.JSONDecodeError as exc:
        print(f"FAIL: {args.tokens} is not valid JSON: {exc}", file=sys.stderr)
        return 1

    rep = validate(doc)
    status = "FAIL" if rep.errors else "PASS"

    if args.json:
        print(
            json.dumps(
                {
                    "status": status,
                    "error_count": len(rep.errors),
                    "warning_count": len(rep.warnings),
                    "errors": rep.errors,
                    "warnings": rep.warnings,
                },
                indent=2,
            )
        )
    else:
        for item in rep.errors:
            print(f"ERROR [{item['id']}] {item['path']}: {item['message']}")
        for item in rep.warnings:
            print(f"WARN  [{item['id']}] {item['path']}: {item['message']}")
        print(f"{status}: {len(rep.errors)} error(s), {len(rep.warnings)} warning(s)")

    return 1 if rep.errors else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(
        encoding="utf-8"
    )  # a cp932 or cp1252 console cannot print Japanese
    sys.stderr.reconfigure(encoding="utf-8")
    sys.exit(main())
