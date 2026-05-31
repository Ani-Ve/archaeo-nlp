#!/usr/bin/env python3
"""Research-oriented place statistics, confidence filters, and audit samples."""

from __future__ import annotations

import argparse
import json
import random
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from archaeo_nlp.hin.store import HinCorpusStore
from archaeo_nlp.place_extractor import PlaceExtractor

PRESETS: dict[str, set[str] | None] = {
    "conservative": {"high"},
    "rivers_and_cities": {"high", "disputed_identification"},
    "literary_geography": {"high", "literary_historical", "literary_traditional", "traditional"},
    "epic_narrative": {
        "high",
        "literary_historical",
        "literary_traditional",
        "traditional",
        "traditional_literary",
    },
    "buddhist_historic": {"high"},
    "all_except_mythic": None,
}

EXCLUDE_MYTHIC = {"mythic_cosmographic"}


def _allowed_confidence(preset: str, extra: list[str] | None) -> set[str] | None:
    if extra:
        return set(extra)
    allowed = PRESETS.get(preset)
    if allowed is None and preset == "all_except_mythic":
        return None
    if allowed is None:
        raise SystemExit(f"Unknown preset: {preset}. Choose from: {', '.join(PRESETS)}")
    return allowed


def _passes(confidence: str, allowed: set[str] | None) -> bool:
    if confidence in EXCLUDE_MYTHIC and allowed is None:
        return False
    if allowed is None:
        return confidence not in EXCLUDE_MYTHIC
    return confidence in allowed


def _snippet(text: str, start: int, end: int, window: int = 120) -> str:
    a = max(0, start - window)
    b = min(len(text), end + window)
    snippet = text[a:b].replace("\n", " ")
    if a > 0:
        snippet = "…" + snippet
    if b < len(text):
        snippet = snippet + "…"
    return snippet


def main() -> int:
    parser = argparse.ArgumentParser(description="Build research report and audit sample.")
    parser.add_argument(
        "--preset",
        default="literary_geography",
        choices=list(PRESETS),
        help="Which confidence tiers to include in counts and samples.",
    )
    parser.add_argument(
        "--confidence",
        nargs="*",
        help="Override preset with explicit confidence values.",
    )
    parser.add_argument("--sample-size", type=int, default=40, help="Audit rows to export.")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=ROOT / "data" / "hin" / "research",
    )
    parser.add_argument(
        "--index",
        type=Path,
        default=ROOT / "data" / "hin" / "all_places_index.json",
        help="Existing index JSON (optional; regenerated if missing).",
    )
    args = parser.parse_args()

    allowed = _allowed_confidence(args.preset, args.confidence)
    out_dir = args.output_dir
    out_dir.mkdir(parents=True, exist_ok=True)

    if not args.index.is_file():
        print(f"Index not found at {args.index}; run scripts/extract_all_places.py first.")
        return 1

    index = json.loads(args.index.read_text(encoding="utf-8"))
    store = HinCorpusStore(ROOT / "data" / "hin", ROOT / "data" / "vedas")
    extractor = PlaceExtractor()

    pool: list[dict] = []
    by_form: dict[str, int] = defaultdict(int)
    by_place_id: dict[str, int] = defaultdict(int)
    by_corpus: dict[str, int] = defaultdict(int)
    by_confidence: dict[str, int] = defaultdict(int)

    for corpus in store.list_corpora():
        if not corpus["available"]:
            continue
        cid = corpus["id"]
        for record in store.load_corpus(cid):
            text = record.get("text") or ""
            if len(text) < 20:
                continue
            for mention in extractor.extract_all(text):
                if not mention.resolved:
                    continue
                conf = mention.resolved.confidence
                if not _passes(conf, allowed):
                    continue
                by_form[mention.matched_text.lower()] += 1
                by_place_id[mention.resolved.place_id] += 1
                by_corpus[cid] += 1
                by_confidence[conf] += 1
                pool.append(
                    {
                        "passage_id": record.get("id"),
                        "corpus_id": cid,
                        "corpus_name": record.get("corpus_name"),
                        "translator": record.get("translator"),
                        "source_url": record.get("source_url"),
                        "matched_text": mention.matched_text,
                        "place_id": mention.resolved.place_id,
                        "modern_name": mention.resolved.modern_name,
                        "confidence": conf,
                        "start": mention.start,
                        "end": mention.end,
                        "snippet": _snippet(text, mention.start, mention.end),
                    }
                )

    rng = random.Random(args.seed)
    sample = rng.sample(pool, min(args.sample_size, len(pool))) if pool else []

    filtered_forms = []
    for row in index.get("places", []):
        conf = row.get("confidence")
        if conf and _passes(conf, allowed):
            filtered_forms.append(row)

    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "preset": args.preset,
        "confidence_filter": sorted(allowed) if allowed else "all_except_mythic",
        "method": index.get("method", {}),
        "caveats": [
            "Detection is gazetteer substring matching on English translations.",
            "Homonyms (e.g. Bharata tribe vs. person) are not disambiguated.",
            "Archaeology fields are brief summaries, not excavation citations.",
            "Use audit_sample.jsonl for manual precision checks before publishing.",
        ],
        "total_mentions_in_filter": len(pool),
        "unique_surface_forms_in_filter": len(by_form),
        "unique_place_ids_in_filter": len(by_place_id),
        "mentions_by_confidence": dict(sorted(by_confidence.items(), key=lambda x: -x[1])),
        "top_forms": [
            {"form": k, "count": v}
            for k, v in sorted(by_form.items(), key=lambda x: -x[1])[:30]
        ],
        "top_place_ids": [
            {"place_id": k, "count": v}
            for k, v in sorted(by_place_id.items(), key=lambda x: -x[1])[:30]
        ],
        "mentions_by_corpus": dict(sorted(by_corpus.items(), key=lambda x: -x[1])),
        "index_forms_in_filter": len(filtered_forms),
    }

    report_path = out_dir / f"report_{args.preset}.json"
    sample_path = out_dir / f"audit_sample_{args.preset}.jsonl"
    checklist_path = out_dir / "validation_checklist.md"

    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    with sample_path.open("w", encoding="utf-8") as fh:
        for row in sample:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")

    checklist_path.write_text(CHECKLIST, encoding="utf-8")

    print(f"Preset: {args.preset}")
    print(f"Mentions in filter: {report['total_mentions_in_filter']}")
    print(f"Unique forms: {report['unique_surface_forms_in_filter']}")
    print(f"Report: {report_path}")
    print(f"Audit sample ({len(sample)} rows): {sample_path}")
    print(f"Checklist: {checklist_path}")
    return 0


CHECKLIST = """# Place extraction — research validation checklist

Use this when citing the archaeo-nlp corpus in a paper or thesis.

## 1. Methods paragraph (copy and adapt)

> Place names were detected by case-insensitive word-boundary matching against a
> curated gazetteer (`data/places/*.json`, N≈166 entries). Matches were aggregated
> by surface form and filtered by mapping confidence tier. This is dictionary recall,
> not supervised NER; precision was estimated on a manual audit sample.

Report: gazetteer version (git commit hash), scripts run, translator corpora included.

## 2. Choose a confidence preset

| Preset | Use when |
|--------|----------|
| `conservative` | Only well-identified rivers/cities (`high`) |
| `rivers_and_cities` | Rigvedic geography + disputed river IDs |
| `literary_geography` | DH / religious studies — what texts *say* |
| `epic_narrative` | Mahabharata/Ramayana place-talk (tribes + cities) |
| `all_except_mythic` | Full gazetteer minus Meru/Jambudvipa-style entries |

```bash
PYTHONPATH=src python3 scripts/places_research_report.py --preset conservative
```

## 3. Manual audit (required before strong claims)

1. Open `data/hin/research/audit_sample_<preset>.jsonl`.
2. For each row, label: **place** / **person-or-tribe** / **other** / **unclear**.
3. Precision ≈ place / (place + person + other). Target ≥90% for `conservative`, ≥70% for `literary_geography`.
4. Record N, preset, date in supplementary materials.

## 4. Discipline-specific checks

### Vedic geography
- Separate **river names** (Sindhu, Sarasvati) from **tribal names** (Bharata, Puru).
- Flag `disputed_identification` — never cite modern map without Witzel/parpola-style sources.
- Note translation (Griffith vs. Keith) in corpus metadata.

### Epic narrative (Mahabharata / Ramayana)
- Treat Kuru, Virata, Bharata as **polities in the text**, not excavated borders.
- Cross-check counts against a hand-read chapter sample.

### Buddhist / historic sites
- Prefer `conservative` preset (Nalanda, Sarnath, Rajgir).
- Archaeology blurbs are pointers — cite ASI reports or published monographs.

## 5. What you can claim

| Claim | OK? |
|-------|-----|
| "The gazetteer term X appears N times in corpus Y" | Yes, if audit precision acceptable |
| "Passages co-mention rivers A and B" | Yes, with passage_ids cited |
| "X is archaeologically proven to be Y" | **No** — use primary archaeology literature |
| "Complete list of all places in the Vedas" | **No** — gazetteer is incomplete |

## 6. Reproduce

```bash
PYTHONPATH=src python3 scripts/extract_all_places.py
PYTHONPATH=src python3 scripts/places_research_report.py --preset literary_geography --sample-size 50
```
"""

if __name__ == "__main__":
    raise SystemExit(main())
