#!/usr/bin/env python3
"""Scrape Hindu Veda English translations from sacred-texts.com for NLP."""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from archaeo_nlp.vedas.corpora import CORPUS_BY_ID, VEDA_CORPORA
from archaeo_nlp.vedas.scraper import scrape_vedas


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Download Veda texts from sacred-texts.com (Hinduism index, Vedas section) "
            "and write JSONL + plain-text corpora under data/vedas/."
        )
    )
    parser.add_argument(
        "--corpus",
        action="append",
        dest="corpora",
        metavar="ID",
        help=(
            "Corpus to scrape (repeatable). Default: all. "
            f"Choices: {', '.join(CORPUS_BY_ID)}"
        ),
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=ROOT / "data" / "vedas",
        help="Output directory (default: data/vedas)",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Max pages per corpus (for testing)",
    )
    parser.add_argument(
        "--delay",
        type=float,
        default=0.75,
        help="Seconds between HTTP requests (default: 0.75)",
    )
    parser.add_argument(
        "--no-resume",
        action="store_true",
        help="Re-scrape all pages instead of using checkpoints",
    )
    parser.add_argument(
        "--discover-only",
        action="store_true",
        help="Only discover and save URL lists, do not download content",
    )
    parser.add_argument(
        "--list",
        action="store_true",
        help="List available corpora and exit",
    )
    parser.add_argument("-v", "--verbose", action="store_true")
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(levelname)s %(message)s",
    )

    if args.list:
        for c in VEDA_CORPORA:
            print(f"{c.id:28}  {c.name}  ({c.translator}, {c.year})")
        return 0

    stats = scrape_vedas(
        output_dir=args.output,
        corpus_ids=args.corpora,
        limit=args.limit,
        resume=not args.no_resume,
        delay=args.delay,
        discover_only=args.discover_only,
    )

    for s in stats:
        print(
            f"{s.corpus_id}: discovered={s.discovered} scraped={s.scraped} "
            f"skipped={s.skipped} failed={s.failed}"
        )
        if s.errors and args.verbose:
            for err in s.errors[:5]:
                print(f"  error: {err}")

    print(f"Output written to {args.output.resolve()}")
    return 0 if all(s.failed == 0 for s in stats) else 1


if __name__ == "__main__":
    raise SystemExit(main())
