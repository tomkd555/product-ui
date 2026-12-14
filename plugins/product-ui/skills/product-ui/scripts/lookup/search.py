#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# Modified from ui-ux-pro-max-skill (MIT, Next Level Builder); licence: ../../data/LICENSE.ui-ux-pro-max.txt
"""
product-ui lookup - BM25 search engine for UI/UX style guides
Usage: python search.py "<query>" [--domain <domain>] [--stack <stack>] [--max-results 3]
       python search.py "<query>" --design-system [-p "Project Name"]
       python search.py "<query>" --design-system --persist [-p "Project Name"] [--page "dashboard"]

Domains: product, style, typography, color, landing, chart, ux, web, icons
Stacks: react, nextjs, vue, svelte, astro, swiftui, react-native, flutter, nuxtjs, nuxt-ui, html-tailwind, shadcn, jetpack-compose, threejs, angular, laravel, javafx, wpf, winui, avalonia, uno, uwp

Surface and language (design system):
  --surface    saas (default) and desktop leave out the landing-page pattern, style and key effects; lp keeps them
  --lang       "ja" limits the font pairing to rows with a Japanese family; also filters --domain typography

Persistence (Master + Overrides pattern):
  --persist    Save design system to design-system/<project-slug>/MASTER.md
  --page       Also create a page-specific override file in design-system/<project-slug>/pages/
"""

import argparse
import io
import os
import sys

from core import AVAILABLE_STACKS, CSV_CONFIG, MAX_RESULTS, search, search_stack

sys.path.insert(
    0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
)  # colour.py and validate_tokens.py live in scripts/
from design_system import (  # noqa: E402
    generate_design_system,
    japanese_filter,
    mark_rejected_fonts,
)
from ds_rows import mark_default_colours, search_typography  # noqa: E402

# Force UTF-8 for stdout/stderr to handle emojis on Windows (cp1252 default)
if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
if sys.stderr.encoding and sys.stderr.encoding.lower() != "utf-8":
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8")


def format_output(result):
    """Format results for Claude consumption (token-optimized)"""
    if "error" in result:
        return f"Error: {result['error']}"

    output = []
    if result.get("stack"):
        output.append(f"## Stack guidelines")
        output.append(f"**Stack:** {result['stack']} | **Query:** {result['query']}")
    else:
        output.append(f"## Search results")
        output.append(f"**Domain:** {result['domain']} | **Query:** {result['query']}")
    output.append(
        f"**Source:** {result['file']} | **Found:** {result['count']} results\n"
    )

    for i, row in enumerate(result["results"], 1):
        output.append(f"### Result {i}")
        for key, value in row.items():
            value_str = str(value)
            if len(value_str) > 300:
                value_str = value_str[:300] + "..."
            output.append(f"- **{key}:** {value_str}")
        output.append("")

    return "\n".join(output)


if __name__ == "__main__":
    sys.stdout.reconfigure(
        encoding="utf-8"
    )  # a cp932 or cp1252 console cannot print Japanese
    sys.stderr.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="product-ui lookup")
    parser.add_argument("query", help="Search query")
    parser.add_argument(
        "--domain", "-d", choices=list(CSV_CONFIG.keys()), help="Search domain"
    )
    parser.add_argument(
        "--stack",
        "-s",
        choices=AVAILABLE_STACKS,
        help=f"Stack-specific search. Available: {', '.join(AVAILABLE_STACKS)}",
    )
    parser.add_argument(
        "--max-results",
        "-n",
        type=int,
        default=MAX_RESULTS,
        help="Max results (default: 3)",
    )
    parser.add_argument("--json", action="store_true", help="Output as JSON")
    # Design system generation
    parser.add_argument(
        "--design-system",
        "-ds",
        action="store_true",
        help="Generate complete design system recommendation",
    )
    parser.add_argument(
        "--project-name",
        "-p",
        type=str,
        default=None,
        help="Project name for design system output",
    )
    parser.add_argument(
        "--format",
        "-f",
        choices=["ascii", "markdown"],
        default="ascii",
        help="Output format for design system",
    )
    parser.add_argument(
        "--surface",
        choices=["saas", "lp", "desktop"],
        default="saas",
        help="Design system surface: saas (application screen, default), lp (landing page) or desktop (an application in its own window, which takes the saas data)",
    )
    parser.add_argument(
        "--lang",
        type=str,
        default=None,
        help="Interface language, e.g. ja: limits font pairings to rows with a Japanese family",
    )
    # Persistence (Master + Overrides pattern)
    parser.add_argument(
        "--persist",
        action="store_true",
        help="Save design system to design-system/<project-slug>/MASTER.md (creates hierarchical structure)",
    )
    parser.add_argument(
        "--page",
        type=str,
        default=None,
        help="Create page-specific override file in design-system/<project-slug>/pages/",
    )
    parser.add_argument(
        "--output-dir",
        "-o",
        type=str,
        default=None,
        help="Output directory for persisted files (default: current directory)",
    )

    args = parser.parse_args()

    # Design system takes priority
    if args.design_system:
        result = generate_design_system(
            args.query,
            args.project_name,
            args.format,
            persist=args.persist,
            page=args.page,
            output_dir=args.output_dir,
            surface=args.surface,
            lang=args.lang,
        )
        print(result)

        # Print persistence confirmation
        if args.persist:
            project_slug = (args.project_name or args.query).lower().replace(" ", "-")
            print("\n" + "=" * 60)
            print(f"✅ Design system persisted to design-system/{project_slug}/")
            print(
                f"   📄 design-system/{project_slug}/MASTER.md (Global Source of Truth)"
            )
            if args.page:
                page_filename = args.page.lower().replace(" ", "-")
                print(
                    f"   📄 design-system/{project_slug}/pages/{page_filename}.md (Page Overrides)"
                )
            print("")
            print(
                f"📖 Usage: When building a page, check design-system/{project_slug}/pages/[page].md first."
            )
            print(
                f"   If exists, its rules override MASTER.md. Otherwise, use MASTER.md."
            )
            print("=" * 60)
    # Stack search
    elif args.stack:
        result = search_stack(args.query, args.stack, args.max_results)
        if args.json:
            import json

            print(json.dumps(result, indent=2, ensure_ascii=False))
        else:
            print(format_output(result))
    # Domain search
    else:
        keep = japanese_filter(args.lang) if args.domain == "typography" else None
        result = (
            search_typography(args.query, args.max_results, keep)
            if keep
            else search(args.query, args.domain, args.max_results)
        )
        if args.domain == "typography":
            mark_rejected_fonts(result.get("results", []))
        elif args.domain == "color":
            mark_default_colours(result.get("results", []))
        if args.json:
            import json

            print(json.dumps(result, indent=2, ensure_ascii=False))
        else:
            print(format_output(result))
