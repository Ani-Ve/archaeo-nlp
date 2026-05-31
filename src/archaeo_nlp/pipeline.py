from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path

from archaeo_nlp.classifier import ClassificationResult, DocumentClassifier
from archaeo_nlp.dating import DateMention, extract_dates
from archaeo_nlp.entities import Entity, EntityExtractor
from archaeo_nlp.lexicon import DomainLexicon
from archaeo_nlp.places import ResolvedLocation
from archaeo_nlp.place_extractor import PlaceExtractor
from archaeo_nlp.terms import extract_key_terms


@dataclass
class AnalysisResult:
    text: str
    document_type: ClassificationResult
    entities: list[Entity]
    dates: list[DateMention]
    key_terms: list[tuple[str, int]]
    locations: list[ResolvedLocation]

    def to_dict(self) -> dict:
        return {
            "text": self.text,
            "document_type": {
                "label": self.document_type.label,
                "pretty_label": DocumentClassifier.pretty_label(self.document_type.label),
                "confidence": self.document_type.confidence,
                "scores": self.document_type.scores,
            },
            "entities": [
                {
                    "text": entity.text,
                    "label": entity.label,
                    "start": entity.start,
                    "end": entity.end,
                    "metadata": entity.metadata,
                }
                for entity in self.entities
            ],
            "dates": [asdict(date) for date in self.dates],
            "key_terms": [{"term": term, "count": count} for term, count in self.key_terms],
            "locations": [loc.to_dict() for loc in self.locations],
        }


class ArchaeoPipeline:
    """End-to-end archaeology NLP pipeline."""

    def __init__(self, project_root: Path | None = None) -> None:
        root = project_root or Path(__file__).resolve().parents[2]
        self.project_root = root
        self.lexicon = DomainLexicon(root / "data" / "lexicon")
        self.places = PlaceExtractor()
        self.extractor = EntityExtractor(self.lexicon, self.places)
        self.classifier = DocumentClassifier()
        samples_path = root / "data" / "samples" / "sample_texts.json"
        self.classifier.fit_from_samples(samples_path)

    def analyze(self, text: str) -> AnalysisResult:
        cleaned = " ".join(text.split())
        locations = [
            m.resolved for m in self.places.extract_all(cleaned) if m.resolved
        ]
        entities = self.extractor.extract(cleaned)
        dates = extract_dates(cleaned)
        key_terms = extract_key_terms(cleaned, self.lexicon)
        document_type = self.classifier.classify(cleaned)
        return AnalysisResult(
            text=cleaned,
            document_type=document_type,
            entities=entities,
            dates=dates,
            key_terms=key_terms,
            locations=locations,
        )

    def analyze_file(self, path: Path) -> AnalysisResult:
        content = path.read_text(encoding="utf-8")
        return self.analyze(content)

    def analyze_samples(self) -> list[AnalysisResult]:
        samples_path = self.project_root / "data" / "samples" / "sample_texts.json"
        with samples_path.open(encoding="utf-8") as handle:
            samples = json.load(handle)
        return [self.analyze(item["text"]) for item in samples]
