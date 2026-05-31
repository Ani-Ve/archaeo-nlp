"""Generic text statistics and term extraction for literary / sacred texts."""

from __future__ import annotations

import json
import re
from collections import Counter
from dataclasses import asdict, dataclass
from pathlib import Path

from archaeo_nlp.places import PlacesGazetteer, ResolvedLocation

TOKEN_PATTERN = re.compile(r"\b[a-zA-Z][a-zA-Z'\-]{2,}\b")
STOPWORDS = {
    "the", "and", "with", "from", "that", "this", "were", "was", "for", "are",
    "his", "her", "him", "she", "you", "your", "they", "their", "them", "have",
    "has", "had", "not", "but", "all", "who", "which", "when", "what", "shall",
    "will", "may", "thy", "thou", "thee", "unto", "upon", "into", "hath", "doth",
}


@dataclass
class TextAnalyticsResult:
    char_count: int
    word_count: int
    line_count: int
    unique_words: int
    avg_word_length: float
    top_terms: list[dict]
    vedic_matches: list[dict]
    locations: list[dict]

    def to_dict(self) -> dict:
        return asdict(self)


class TextAnalytics:
    def __init__(
        self,
        lexicon_path: Path | None = None,
        gazetteer_path: Path | None = None,
    ) -> None:
        self.vedic_terms: dict[str, list[str]] = {}
        if lexicon_path and lexicon_path.exists():
            with lexicon_path.open(encoding="utf-8") as handle:
                self.vedic_terms = json.load(handle)
        self.places = PlacesGazetteer(gazetteer_path) if gazetteer_path else PlacesGazetteer()

    def analyze(self, text: str, top_k: int = 12) -> TextAnalyticsResult:
        cleaned = text.strip()
        lines = [ln for ln in cleaned.splitlines() if ln.strip()]
        tokens = [m.group(0).lower() for m in TOKEN_PATTERN.finditer(cleaned)]
        counts = Counter(t for t in tokens if t not in STOPWORDS)

        word_count = len(tokens)
        unique = len(set(tokens))
        avg_len = (
            sum(len(t) for t in tokens) / word_count if word_count else 0.0
        )

        top_terms = [
            {"term": term, "count": count}
            for term, count in counts.most_common(top_k)
        ]

        vedic_matches = self._find_vedic_terms(cleaned)
        locations = [loc.to_dict() for loc in self.places.resolve(cleaned)]

        return TextAnalyticsResult(
            char_count=len(cleaned),
            word_count=word_count,
            line_count=len(lines) or (1 if cleaned else 0),
            unique_words=unique,
            avg_word_length=round(avg_len, 2),
            top_terms=top_terms,
            vedic_matches=vedic_matches,
            locations=locations,
        )

    def resolve_locations(self, text: str) -> list[ResolvedLocation]:
        return self.places.resolve(text)

    def _find_vedic_terms(self, text: str) -> list[dict]:
        if not self.vedic_terms:
            return []
        found: list[dict] = []
        lower = text.lower()
        for category, terms in self.vedic_terms.items():
            for term in terms:
                pattern = re.compile(rf"\b{re.escape(term)}\b", re.I)
                for match in pattern.finditer(text):
                    found.append(
                        {
                            "text": match.group(0),
                            "label": category.upper(),
                            "start": match.start(),
                            "end": match.end(),
                        }
                    )
        found.sort(key=lambda item: item["start"])
        return self._merge_overlaps(found)

    @staticmethod
    def _merge_overlaps(matches: list[dict]) -> list[dict]:
        if not matches:
            return []
        merged = [matches[0]]
        for item in matches[1:]:
            prev = merged[-1]
            if item["start"] < prev["end"]:
                continue
            merged.append(item)
        return merged
