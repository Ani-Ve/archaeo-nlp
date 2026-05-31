#!/usr/bin/env python3
"""Scrape the full Hinduism section of sacred-texts.com (/hin/)."""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from archaeo_nlp.hin.scraper import HinduCorpusScraper, scrape_hindu_corpus


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Scrape all Hindu texts from sacred-texts.com/hin/ into data/hin/."
    )
    parser.add_argument(
        "--collection",
        action="append",
        dest="collections",
        metavar="ID",
        help="Only scrape these collection ids (from catalog.json)",
    )
    parser.add_argument(
        "--skip",
        action="append",
        dest="skip",
        metavar="ID",
        help="Skip collection ids (e.g. rigveda_griffith if already complete)",
    )
    parser.add_argument("--output", type=Path, default=ROOT / "data" / "hin")
    parser.add_argument("--limit", type=int, default=None, help="Max pages per collection")
    parser.add_argument("--delay", type=float, default=0.75)
    parser.add_argument("--no-resume", action="store_true")
    parser.add_argument("--discover-only", action="store_true")
    parser.add_argument("--refresh-catalog", action="store_true")
    parser.add_argument("--no-import-legacy", action="store_true")
    parser.add_argument(
        "--only-missing",
        action="store_true",
        help="Scrape only collections with no data/hin/raw/<id>/ folder yet",
    )
    parser.add_argument("--list", action="store_true")
    parser.add_argument("-v", "--verbose", action="store_true")
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(levelname)s %(message)s",
    )

    scraper = HinduCorpusScraper(output_dir=args.output, delay_seconds=args.delay)

    if args.list:
        catalog = scraper.load_catalog(refresh=args.refresh_catalog)
        for c in catalog:
            zip_note = " [zip]" if c.zip_url else ""
            print(f"{c.id:32} {c.name[:50]}{zip_note}")
        print(f"\n{len(catalog)} collections")
        return 0

    if not args.no_import_legacy:
        scraper.import_legacy_vedas()

    collection_ids = args.collections
    if args.only_missing:
        skip = set(args.skip or [])
        raw_root = args.output / "raw"
        catalog = scraper.load_catalog(refresh=args.refresh_catalog)

        def _needs_scrape(cid: str) -> bool:
            raw_dir = raw_root / cid
            if not raw_dir.is_dir():
                return True
            pages = [
                p
                for p in raw_dir.glob("*.json")
                if not p.name.startswith("_")
            ]
            return len(pages) == 0

        collection_ids = [
            c.id for c in catalog if c.id not in skip and _needs_scrape(c.id)
        ]
        print(f"Only missing/incomplete: {len(collection_ids)} collections")
        if not collection_ids:
            print("Nothing to scrape.")
            return 0
        # Stale checkpoints can mark URLs done while raw/ is empty — reset them.
        for cid in collection_ids:
            checkpoint = args.output / "checkpoints" / f"{cid}.json"
            if checkpoint.is_file():
                checkpoint.unlink()
                print(f"  reset checkpoint: {cid}")

    stats = scraper.scrape_all(
        collection_ids=collection_ids if collection_ids is not None else None,
        skip_ids=args.skip,
        limit=args.limit,
        resume=not args.no_resume,
        discover_only=args.discover_only,
        refresh_catalog=args.refresh_catalog,
    )

    for s in stats:
        print(
            f"{s.corpus_id}: discovered={s.discovered} scraped={s.scraped} "
            f"skipped={s.skipped} failed={s.failed}"
        )
    print(f"Output: {args.output.resolve()}")
    return 0 if all(s.failed == 0 for s in stats) else 1


if __name__ == "__main__":
    raise SystemExit(main())
