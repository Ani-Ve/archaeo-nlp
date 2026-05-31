#!/usr/bin/env python3
"""Find every place mention across the scraped corpus."""

from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from archaeo_nlp.hin.store import HinCorpusStore
from archaeo_nlp.place_extractor import PlaceExtractor
from archaeo_nlp.places import GAZETTEER_FILES


def main() -> int:
    parser = argparse.ArgumentParser(description="Extract all place mentions from corpus.")
    parser.add_argument("--output", type=Path, default=ROOT / "data" / "hin" / "all_places_index.json")
    parser.add_argument("--min-count", type=int, default=1)
    parser.add_argument(
        "--include-tribal-and-literary",
        action="store_true",
        help="Also match tribe/person homonyms (Bharata, Kuru, etc.). Default is archaeology-only.",
    )
    args = parser.parse_args()

    store = HinCorpusStore(ROOT / "data" / "hin", ROOT / "data" / "vedas")
    extractor = PlaceExtractor(archaeology_only=not args.include_tribal_and_literary)

    # unique key -> aggregated info
    by_form: dict[str, dict] = {}

    total_mentions = 0
    for corpus in store.list_corpora():
        if not corpus["available"]:
            continue
        for record in store.load_corpus(corpus["id"]):
            text = record.get("text") or ""
            if len(text) < 20:
                continue
            for mention in extractor.extract_all(text):
                key = mention.matched_text.lower().strip()
                if key not in by_form:
                    entry = {
                        "form": mention.matched_text,
                        "count": 0,
                        "mapped": mention.resolved is not None,
                        "sources": set(),
                        "passage_ids": [],
                        "corpora": set(),
                    }
                    if mention.resolved:
                        entry["place_id"] = mention.resolved.place_id
                        entry["ancient_name"] = mention.resolved.ancient_name
                        entry["modern_name"] = mention.resolved.modern_name
                        entry["region"] = mention.resolved.region
                        entry["confidence"] = mention.resolved.confidence
                        entry["archaeology"] = mention.resolved.archaeology
                    else:
                        entry["modern_name"] = None
                        entry["archaeology"] = {}
                    by_form[key] = entry
                row = by_form[key]
                row["count"] += 1
                row["sources"].add(mention.source)
                row["corpora"].add(record.get("corpus_id", ""))
                if len(row["passage_ids"]) < 20:
                    row["passage_ids"].append(record.get("id"))
                total_mentions += 1

    results = []
    for row in by_form.values():
        if row["count"] < args.min_count:
            continue
        results.append(
            {
                "form": row["form"],
                "count": row["count"],
                "mapped": row["mapped"],
                "place_id": row.get("place_id"),
                "ancient_name": row.get("ancient_name"),
                "modern_name": row.get("modern_name"),
                "region": row.get("region"),
                "confidence": row.get("confidence"),
                "archaeology": row.get("archaeology", {}),
                "sources": sorted(row["sources"]),
                "corpora": sorted(row["corpora"]),
                "sample_passage_ids": row["passage_ids"],
            }
        )
    results.sort(key=lambda x: (-x["count"], x["form"].lower()))

    by_confidence: dict[str, int] = defaultdict(int)
    for row in results:
        tier = row.get("confidence") or "unmapped"
        by_confidence[tier] += row["count"]

    args.output.parent.mkdir(parents=True, exist_ok=True)
    summary = {
        "method": {
            "detection": "dictionary_gazetteer_word_boundary",
            "archaeology_only": not args.include_tribal_and_literary,
            "gazetteer_files": list(GAZETTEER_FILES),
            "note": "Archaeology-only mode excludes tribal names, epic characters, and person homonyms (e.g. Gandhari).",
        },
        "total_mention_instances": total_mentions,
        "unique_surface_forms": len(results),
        "mapped_forms": sum(1 for r in results if r["mapped"]),
        "unmapped_forms": sum(1 for r in results if not r["mapped"]),
        "mentions_by_confidence": dict(sorted(by_confidence.items(), key=lambda x: -x[1])),
        "places": results,
    }
    args.output.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    txt_path = args.output.with_suffix(".txt")
    lines = [
        "ALL PLACES MENTIONED IN CORPUS",
        f"Unique forms: {summary['unique_surface_forms']}",
        f"Mapped to modern/archaeology: {summary['mapped_forms']}",
        f"Unmapped (need gazetteer entry): {summary['unmapped_forms']}",
        "",
    ]
    for p in results:
        lines.append("=" * 60)
        lines.append(f"{p['form']}  (×{p['count']})  [{'mapped' if p['mapped'] else 'UNMAPPED'}]")
        if p.get("confidence"):
            lines.append(f"  Confidence: {p['confidence']}")
        if p.get("modern_name"):
            lines.append(f"  Modern: {p['modern_name']}")
        if p.get("archaeology", {}).get("summary"):
            lines.append(f"  Archaeology: {p['archaeology']['summary'][:200]}")
        lines.append(f"  Corpora: {', '.join(p['corpora'][:5])}")
    txt_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(f"Total mention instances: {total_mentions}")
    print(f"Unique place forms: {summary['unique_surface_forms']}")
    print(f"Mapped: {summary['mapped_forms']} | Unmapped: {summary['unmapped_forms']}")
    print(f"JSON: {args.output}")
    print(f"Text: {txt_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
