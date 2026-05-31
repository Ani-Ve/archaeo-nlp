from __future__ import annotations

import re
from dataclasses import dataclass

from archaeo_nlp.dating import DateMention, extract_dates
from archaeo_nlp.lexicon import DomainLexicon, LexiconMatch
from archaeo_nlp.place_extractor import PlaceExtractor


@dataclass(frozen=True)
class Entity:
    text: str
    label: str
    start: int
    end: int
    metadata: dict[str, str | float | None]


SITE_PATTERN = re.compile(
    r"\b(?:Site|Sector|Unit|Locus|Trench)\s+[A-Z0-9][A-Z0-9\-]*(?:\s*,\s*locus\s+\d+)?\b"
    r"|\bgrid reference\s+\d+\b",
    re.IGNORECASE,
)
CONTEXT_PATTERN = re.compile(
    r"\b(?:sealed|primary|secondary|disturbed|in situ|sterile)\s+context\b",
    re.IGNORECASE,
)
METHOD_PATTERN = re.compile(
    r"\b(?:radiocarbon|C14|C-14|luminescence|stratigraphy|typology|"
    r"microwear|stable isotope|XRF|XRD|GIS|LiDAR)\s+analysis\b",
    re.IGNORECASE,
)


class EntityExtractor:
    """Combines lexicon lookup, regex patterns, and date parsing."""

    def __init__(
        self,
        lexicon: DomainLexicon | None = None,
        places: PlaceExtractor | None = None,
    ) -> None:
        self.lexicon = lexicon or DomainLexicon()
        self.places = places or PlaceExtractor()

    def extract(self, text: str) -> list[Entity]:
        entities: list[Entity] = []

        for mention in self.places.extract_all(text):
            if mention.resolved:
                entities.append(mention.resolved.to_entity())
            else:
                entities.append(
                    Entity(
                        text=mention.matched_text,
                        label="PLACE",
                        start=mention.start,
                        end=mention.end,
                        metadata={
                            "source": mention.source,
                            "mapped": "false",
                            "modern_name": None,
                        },
                    )
                )

        for match in self.lexicon.find_matches(text):
            entities.append(
                Entity(
                    text=match.term,
                    label=match.category.upper(),
                    start=match.start,
                    end=match.end,
                    metadata={"source": "lexicon"},
                )
            )

        for pattern, label in (
            (SITE_PATTERN, "SITE_REFERENCE"),
            (CONTEXT_PATTERN, "CONTEXT"),
            (METHOD_PATTERN, "METHOD"),
        ):
            for found in pattern.finditer(text):
                entities.append(
                    Entity(
                        text=found.group(0),
                        label=label,
                        start=found.start(),
                        end=found.end(),
                        metadata={"source": "pattern"},
                    )
                )

        for date in extract_dates(text):
            entities.append(_date_to_entity(date))

        return _dedupe_entities(sorted(entities, key=lambda item: (item.start, -item.end)))

    def by_label(self, text: str) -> dict[str, list[str]]:
        grouped: dict[str, list[str]] = {}
        for entity in self.extract(text):
            grouped.setdefault(entity.label, []).append(entity.text)
        return grouped


def _date_to_entity(date: DateMention) -> Entity:
    return Entity(
        text=date.raw,
        label="DATE",
        start=date.start,
        end=date.end,
        metadata={
            "source": "date_parser",
            "kind": date.kind,
            "value": date.value,
            "unit": date.unit,
        },
    )


def _dedupe_entities(entities: list[Entity]) -> list[Entity]:
    unique: list[Entity] = []
    for entity in sorted(entities, key=lambda item: (item.start, -(item.end - item.start))):
        if any(
            kept.start <= entity.start and entity.end <= kept.end and entity.label != kept.label
            for kept in unique
        ):
            continue
        if any(
            entity.start == kept.start and entity.end == kept.end and entity.label == kept.label
            for kept in unique
        ):
            continue
        unique.append(entity)
    return sorted(unique, key=lambda item: item.start)
