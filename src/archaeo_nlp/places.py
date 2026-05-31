"""Ancient place-name recognition, modern equivalents, and archaeology summaries."""

from __future__ import annotations

import json
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path

@dataclass(frozen=True)
class ResolvedLocation:
    place_id: str
    matched_text: str
    ancient_name: str
    modern_name: str
    modern_names: list[str]
    region: str
    country: str
    periods: list[str]
    confidence: str
    start: int
    end: int
    archaeology: dict

    def to_dict(self) -> dict:
        return {
            "place_id": self.place_id,
            "matched_text": self.matched_text,
            "ancient_name": self.ancient_name,
            "modern_name": self.modern_name,
            "modern_names": self.modern_names,
            "region": self.region,
            "country": self.country,
            "periods": self.periods,
            "confidence": self.confidence,
            "start": self.start,
            "end": self.end,
            "archaeology": self.archaeology,
        }

    def to_entity(self):
        from archaeo_nlp.entities import Entity

        summary = self.archaeology.get("summary", "")
        return Entity(
            text=self.matched_text,
            label="PLACE",
            start=self.start,
            end=self.end,
            metadata={
                "source": "places_gazetteer",
                "place_id": self.place_id,
                "ancient_name": self.ancient_name,
                "modern_name": self.modern_name,
                "region": self.region,
                "country": self.country,
                "confidence": self.confidence,
                "archaeology_summary": summary,
            },
        )


def _normalize(text: str) -> str:
    """Strip diacritics for fuzzy alias matching."""
    decomposed = unicodedata.normalize("NFKD", text)
    return "".join(ch for ch in decomposed if not unicodedata.combining(ch))


GAZETTEER_FILES = (
    "gazetteer.json",
    "indic_geography.json",
    "indic_geography_extended.json",
)


class PlacesGazetteer:
    def __init__(
        self,
        gazetteer_path: Path | None = None,
        *,
        archaeology_only: bool = True,
    ) -> None:
        root = Path(__file__).resolve().parents[2]
        self.archaeology_only = archaeology_only
        self._scope: dict = {}
        self._person_names: set[str] = set()
        self.entries: list[dict] = []
        if gazetteer_path and gazetteer_path.is_file():
            self.entries = json.loads(gazetteer_path.read_text(encoding="utf-8"))
        else:
            places_dir = root / "data" / "places"
            by_id: dict[str, dict] = {}
            for name in GAZETTEER_FILES:
                path = places_dir / name
                if not path.is_file():
                    continue
                data = json.loads(path.read_text(encoding="utf-8"))
                if not isinstance(data, list):
                    continue
                for entry in data:
                    if not isinstance(entry, dict) or "id" not in entry:
                        continue
                    by_id[entry["id"]] = entry
            self.entries = list(by_id.values())
        if archaeology_only:
            scope_path = root / "data" / "places" / "archaeology_scope.json"
            if scope_path.is_file():
                self._scope = json.loads(scope_path.read_text(encoding="utf-8"))
            persons_path = root / "data" / "lexicon" / "epic_and_vedic_persons.json"
            if persons_path.is_file():
                data = json.loads(persons_path.read_text(encoding="utf-8"))
                self._person_names = {n.lower() for n in data.get("person_names", [])}
            self._apply_archaeology_scope()
        self._patterns = self._build_patterns()

    def _apply_archaeology_scope(self) -> None:
        exclude_ids = set(self._scope.get("exclude_ids", []))
        exclude_kinds = set(self._scope.get("exclude_entity_kinds", []))
        self.entries = [
            e
            for e in self.entries
            if e["id"] not in exclude_ids
            and e.get("entity_kind") not in exclude_kinds
        ]

    def _aliases_for_entry(self, entry: dict) -> list[str]:
        pid = entry["id"]
        if self.archaeology_only and pid in self._scope.get("require_multi_word_aliases", {}):
            return list(self._scope["require_multi_word_aliases"][pid])
        names = list(entry.get("ancient_names", []))
        drop = set(self._scope.get("alias_drop", {}).get(pid, []))
        if drop:
            names = [n for n in names if n not in drop]
        return names

    def _is_blocked_person_token(self, matched: str) -> bool:
        if not self.archaeology_only:
            return False
        token = matched.lower().strip()
        if token in self._person_names:
            return True
        if token.endswith("'s") and token[:-2] in self._person_names:
            return True
        return False

    def _build_patterns(self) -> list[tuple[re.Pattern[str], dict, str]]:
        compiled: list[tuple[re.Pattern[str], dict, str]] = []
        for entry in self.entries:
            aliases = self._aliases_for_entry(entry)
            if not aliases:
                continue
            primary = aliases[0]
            for alias in sorted(aliases, key=len, reverse=True):
                escaped = re.escape(alias)
                pattern = re.compile(rf"\b{escaped}\b", re.IGNORECASE)
                compiled.append((pattern, entry, primary))
        return compiled

    def resolve(self, text: str) -> list[ResolvedLocation]:
        found: list[ResolvedLocation] = []
        seen_spans: list[tuple[int, int]] = []

        for pattern, entry, primary in self._patterns:
            for match in pattern.finditer(text):
                matched = match.group(0)
                if self._is_blocked_person_token(matched):
                    continue
                span = (match.start(), match.end())
                if any(
                    not (span[1] <= s[0] or span[0] >= s[1])
                    for s in seen_spans
                ):
                    continue
                seen_spans.append(span)
                arch = entry.get("archaeology", {})
                found.append(
                    ResolvedLocation(
                        place_id=entry["id"],
                        matched_text=matched,
                        ancient_name=primary,
                        modern_name=entry["modern_name"],
                        modern_names=entry.get("modern_names", []),
                        region=entry.get("region", ""),
                        country=entry.get("country", ""),
                        periods=entry.get("periods", []),
                        confidence=entry.get("confidence", "unknown"),
                        start=match.start(),
                        end=match.end(),
                        archaeology=arch,
                    )
                )

        return sorted(found, key=lambda loc: loc.start)

    def resolve_entities(self, text: str) -> list:
        return [loc.to_entity() for loc in self.resolve(text)]
