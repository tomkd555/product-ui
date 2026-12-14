#!/usr/bin/env python3
"""product-ui: deterministic (non-LLM) validation of the profiles under profiles/.

Standard library only. Checks every profile file: its fields, the set each value is drawn from,
its sources and its products. The source of record for these rules is references/profiles.md;
change that file first when a rule changes.

An error means a profile cannot be used: patterns/resolve.py would write a Conventions table the
build and the checks read wrongly.

CLI:
    python validate.py [<profiles dir>] [--json]

Exit codes: 0 = PASS (no errors), 1 = FAIL (one or more errors).
"""

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import conventions  # noqa: E402
from profile_rules import Report, check_profile  # noqa: E402


def validate(directory):
    rep = Report()
    seen = set()
    for name in conventions.profile_files(directory):
        try:
            with open(os.path.join(directory, name), encoding="utf-8") as handle:
                doc = json.load(handle)
        except ValueError as exc:
            rep.error("PFV1", name, f"not valid JSON: {exc}")
            continue
        check_profile(name, doc, rep)
        if isinstance(doc, dict) and isinstance(doc.get("id"), str):
            if doc["id"] in seen:
                rep.error("PFV2", name, f"id `{doc['id']}` is used by another file")
            seen.add(doc["id"])
    return rep, len(seen)


def main():
    parser = argparse.ArgumentParser(description="Validate the product-ui profiles.")
    parser.add_argument(
        "dir", nargs="?", default=conventions.PROFILE_DIR, help="the profiles directory"
    )
    parser.add_argument(
        "--json", action="store_true", help="emit machine-readable output"
    )
    args = parser.parse_args()
    if not os.path.isdir(args.dir):
        print(f"FAIL: no such directory: {args.dir}", file=sys.stderr)
        return 1
    rep, count = validate(args.dir)
    status = "FAIL" if rep.errors else "PASS"
    if args.json:
        print(
            json.dumps(
                {
                    "status": status,
                    "profiles": count,
                    "error_count": len(rep.errors),
                    "errors": rep.errors,
                },
                indent=2,
                ensure_ascii=False,
            )
        )
    else:
        for item in rep.errors:
            print(f"ERROR [{item['id']}] {item['path']}: {item['message']}")
        print(f"{status}: {count} profile(s), {len(rep.errors)} error(s)")
    return 1 if rep.errors else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(
        encoding="utf-8"
    )  # a cp932 or cp1252 console cannot print Japanese
    sys.stderr.reconfigure(encoding="utf-8")
    sys.exit(main())
