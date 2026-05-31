#!/usr/bin/env python3
"""Build interactive text files: sacred text + places + archaeology."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from archaeo_nlp.hin.interactive_export import (
    DEFAULT_GLOSSARY,
    DEFAULT_OUTPUT,
    build_interactive_corpus,
)


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Create interactive_corpus.txt: each passage with full text, "
            "ancient→modern place names, and archaeology notes."
        )
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
        help=f"Main file (default: {DEFAULT_OUTPUT})",
    )
    parser.add_argument(
        "--glossary",
        type=Path,
        default=DEFAULT_GLOSSARY,
        help=f"Place glossary (default: {DEFAULT_GLOSSARY})",
    )
    parser.add_argument(
        "--append",
        action="store_true",
        help="Only add newly scraped passages (keeps existing file)",
    )
    parser.add_argument(
        "--rebuild",
        action="store_true",
        help="Rewrite the full file from scratch",
    )
    args = parser.parse_args()

    stats = build_interactive_corpus(
        output_path=args.output,
        glossary_path=args.glossary,
        append=args.append and not args.rebuild,
        rebuild=args.rebuild,
    )

    print(f"Passages in file: {stats.records_written} new this run")
    if stats.records_skipped:
        print(f"Skipped (duplicates/already exported): {stats.records_skipped}")
    print(f"Place mentions in passages: {stats.places_in_passages}")
    print(f"Unique places in glossary: {stats.unique_places}")
    print(f"Main file: {args.output.resolve()}")
    print(f"Glossary:  {args.glossary.resolve()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
