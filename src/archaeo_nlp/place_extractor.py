"""Detect all place-like names in text: gazetteer, Indic lexicon, and optional spaCy NER."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

from archaeo_nlp.places import PlacesGazetteer, ResolvedLocation

ROOT = Path(__file__).resolve().parents[2]
PLACES_DIR = ROOT / "data" / "places"

STOP_TERMS = {
    "lord", "king", "son", "daughter", "father", "mother", "thus", "then",
    "when", "where", "there", "here", "hymn", "book", "chapter", "section",
    "sacred", "texts", "hinduism", "rig", "veda", "sama", "yajur", "atharva",
    "thee", "thou", "thy", "ye", "we", "they", "him", "her", "his", "one", "two",
}

GEO_SUFFIX = re.compile(
    r"\b(?:river|lake|mountain|hill|forest|plain|land|city|kingdom|country|"
    r"island|sea|ocean|desert|valley|ford|field)\b",
    re.I,
)

CAPITALIZED_PHRASE = re.compile(
    r"\b([A-Z][a-z]+(?:['\-][A-Z]?[a-z]+)?(?:\s+[A-Z][a-z]+){0,3})\b"
)


@dataclass
class PlaceMention:
    matched_text: str
    start: int
    end: int
    source: str
    resolved: ResolvedLocation | None

    def to_dict(self) -> dict:
        base = {
            "matched_text": self.matched_text,
            "start": self.start,
            "end": self.end,
            "source": self.source,
            "mapped": self.resolved is not None,
        }
        if self.resolved:
            base.update(self.resolved.to_dict())
        else:
            base["modern_name"] = None
            base["archaeology"] = {}
        return base


class PlaceExtractor:
    def __init__(
        self,
        places_dir: Path | None = None,
        *,
        archaeology_only: bool = True,
        use_heuristics: bool = False,
        use_spacy: bool | None = None,
    ) -> None:
        self.places_dir = places_dir or PLACES_DIR
        self.archaeology_only = archaeology_only
        self.use_heuristics = use_heuristics
        if use_spacy is None:
            use_spacy = not archaeology_only
        self.use_spacy = use_spacy
        self.gazetteer = PlacesGazetteer(archaeology_only=archaeology_only)
        self._deity_terms = self._load_deity_terms()
        self._spacy_nlp = None
        if use_spacy:
            self._try_load_spacy()

    def _load_deity_terms(self) -> set[str]:
        path = ROOT / "data" / "lexicon" / "vedic_terms.json"
        if not path.exists():
            return set()
        data = json.loads(path.read_text(encoding="utf-8"))
        terms: set[str] = set()
        for group in data.values():
            for t in group:
                terms.add(t.lower())
                terms.add(re.sub(r"[^a-z]", "", t.lower()))
        return terms

    def _try_load_spacy(self) -> None:
        try:
            import spacy

            self._spacy_nlp = spacy.load("en_core_web_sm")
        except Exception:
            self._spacy_nlp = None

    def _is_deity_or_stop(self, text: str) -> bool:
        low = text.lower().strip()
        if low in STOP_TERMS:
            return True
        if low in self._deity_terms:
            return True
        if len(low) < 3:
            return True
        return False

    def _from_gazetteer(self, text: str, seen: set[tuple[int, int]]) -> list[PlaceMention]:
        out: list[PlaceMention] = []
        for loc in self.gazetteer.resolve(text):
            if self.archaeology_only and self._is_deity_or_stop(loc.matched_text):
                continue
            span = (loc.start, loc.end)
            if span in seen:
                continue
            seen.add(span)
            out.append(
                PlaceMention(
                    matched_text=loc.matched_text,
                    start=loc.start,
                    end=loc.end,
                    source="gazetteer",
                    resolved=loc,
                )
            )
        return out

    def _from_spacy(self, text: str, seen: set[tuple[int, int]]) -> list[PlaceMention]:
        if not self._spacy_nlp:
            return []
        out: list[PlaceMention] = []
        doc = self._spacy_nlp(text[:500000])
        for ent in doc.ents:
            if ent.label_ not in ("GPE", "LOC", "FAC"):
                continue
            if self._is_deity_or_stop(ent.text):
                continue
            span = (ent.start_char, ent.end_char)
            if span in seen:
                continue
            seen.add(span)
            resolved = self.gazetteer.resolve(ent.text)
            res = resolved[0] if resolved else None
            out.append(
                PlaceMention(
                    matched_text=ent.text,
                    start=ent.start_char,
                    end=ent.end_char,
                    source="spacy_ner",
                    resolved=res,
                )
            )
        return out

    def _from_heuristics(self, text: str, seen: set[tuple[int, int]]) -> list[PlaceMention]:
        out: list[PlaceMention] = []
        for match in CAPITALIZED_PHRASE.finditer(text):
            phrase = match.group(1).strip()
            if self._is_deity_or_stop(phrase):
                continue
            window = text[max(0, match.start() - 40) : match.end() + 40]
            if not GEO_SUFFIX.search(window) and " " not in phrase:
                if phrase[0].isupper() and len(phrase) < 6:
                    continue
            span = (match.start(1), match.end(1))
            if span in seen:
                continue
            seen.add(span)
            resolved = self.gazetteer.resolve(phrase)
            res = resolved[0] if resolved else None
            if res is None and len(phrase.split()) == 1 and phrase[0].islower():
                continue
            out.append(
                PlaceMention(
                    matched_text=phrase,
                    start=match.start(1),
                    end=match.end(1),
                    source="heuristic",
                    resolved=res,
                )
            )
        return out

    def extract_all(self, text: str) -> list[PlaceMention]:
        seen: set[tuple[int, int]] = set()
        mentions: list[PlaceMention] = []
        mentions.extend(self._from_gazetteer(text, seen))
        if self.use_spacy:
            mentions.extend(self._from_spacy(text, seen))
        if self.use_heuristics:
            mentions.extend(self._from_heuristics(text, seen))
        return sorted(mentions, key=lambda m: m.start)
