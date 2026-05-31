#!/usr/bin/env python3
"""Find frequent capitalized tokens that may be unmapped place names."""

from __future__ import annotations

import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from archaeo_nlp.hin.store import HinCorpusStore
from archaeo_nlp.places import PlacesGazetteer

TOKEN = re.compile(r"\b[A-Z][a-z]{2,}(?:['\-][A-Za-z]+)?\b")
STOP = {
    "The", "And", "But", "For", "With", "From", "That", "This", "They",
    "Him", "Her", "His", "Who", "When", "Where", "Then", "Thus", "Lord",
    "King", "Son", "Book", "Hymn", "Chapter", "Section", "Sacred", "Texts",
    "Rig", "Veda", "Griffith", "Max", "Muller", "Bloomfield", "Keith",
}


def main() -> int:
    store = HinCorpusStore(ROOT / "data" / "hin", ROOT / "data" / "vedas")
    gaz = PlacesGazetteer()
    known = set()
    for entry in gaz.entries:
        for name in entry["ancient_names"]:
            known.add(name.lower())

    counts: Counter[str] = Counter()
    for corpus in store.list_corpora():
        if not corpus["available"]:
            continue
        for record in store.load_corpus(corpus["id"]):
            for m in TOKEN.finditer(record.get("text") or ""):
                w = m.group(0)
                if w in STOP or w.lower() in known:
                    continue
                counts[w] += 1

    candidates = [
        {"form": w, "count": c}
        for w, c in counts.most_common(500)
        if c >= 5
    ]
    out = ROOT / "data" / "places" / "candidates_to_map.json"
    out.write_text(json.dumps(candidates, indent=2), encoding="utf-8")
    print(f"Wrote {len(candidates)} candidates (≥5 occurrences) to {out}")
    for c in candidates[:25]:
        print(f"  {c['form']:20} {c['count']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
