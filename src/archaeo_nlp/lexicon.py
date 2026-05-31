from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class LexiconMatch:
    term: str
    category: str
    start: int
    end: int


class DomainLexicon:
    """Loads archaeology domain terms and finds them in text."""

    def __init__(self, lexicon_dir: Path | None = None) -> None:
        root = Path(__file__).resolve().parents[2]
        self.lexicon_dir = lexicon_dir or (root / "data" / "lexicon")
        self.categories = self._load_categories()
        self.patterns = self._build_patterns()

    def _load_categories(self) -> dict[str, list[str]]:
        categories: dict[str, list[str]] = {}
        for path in sorted(self.lexicon_dir.glob("*.json")):
            with path.open(encoding="utf-8") as handle:
                categories[path.stem] = json.load(handle)
        return categories

    def _build_patterns(self) -> dict[str, re.Pattern[str]]:
        patterns: dict[str, re.Pattern[str]] = {}
        for category, terms in self.categories.items():
            ordered = sorted(terms, key=len, reverse=True)
            escaped = [re.escape(term) for term in ordered]
            joined = "|".join(escaped)
            patterns[category] = re.compile(rf"\b(?:{joined})\b", re.IGNORECASE)
        return patterns

    def find_matches(self, text: str) -> list[LexiconMatch]:
        matches: list[LexiconMatch] = []
        for category, pattern in self.patterns.items():
            for found in pattern.finditer(text):
                matches.append(
                    LexiconMatch(
                        term=found.group(0),
                        category=category,
                        start=found.start(),
                        end=found.end(),
                    )
                )
        return sorted(matches, key=lambda item: item.start)
