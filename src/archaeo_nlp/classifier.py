from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline as SklearnPipeline


@dataclass(frozen=True)
class ClassificationResult:
    label: str
    confidence: float
    scores: dict[str, float]


DEFAULT_TRAINING = [
    (
        "excavation_report",
        "Excavation trench unit locus stratigraphy sealed context feature in situ "
        "sterile subsoil recovered pottery sherds hearth posthole burial",
    ),
    (
        "survey",
        "Pedestrian survey surface scatter transect visibility grid reference "
        "recorded no in situ features terrace scatters lithics",
    ),
    (
        "artifact_analysis",
        "Microwear typology XRF XRD compositional analysis attribution obsidian "
        "blade biface debitage manufacture use-wear residue",
    ),
    (
        "bioarchaeology",
        "Inhumation cremation osteology cranial trauma stable isotope diet "
        "pathology adult juvenile individual burial population",
    ),
    (
        "field_notes",
        "Unit locus photographed sampled dense midden charcoal lens cm b.s. "
        "possible cut feature weather note end of day",
    ),
]


class DocumentClassifier:
    """TF-IDF + logistic regression classifier for archaeological document types."""

    def __init__(self) -> None:
        self.model = SklearnPipeline(
            [
                (
                    "tfidf",
                    TfidfVectorizer(
                        lowercase=True,
                        stop_words="english",
                        ngram_range=(1, 2),
                        min_df=1,
                    ),
                ),
                ("clf", LogisticRegression(max_iter=1000)),
            ]
        )
        self.labels: list[str] = []
        self._fitted = False

    def fit_from_samples(self, samples_path: Path) -> None:
        with samples_path.open(encoding="utf-8") as handle:
            samples = json.load(handle)
        texts = [item["text"] for item in samples]
        labels = [item["label"] for item in samples]
        augmented_texts = texts + [text for _, text in DEFAULT_TRAINING]
        augmented_labels = labels + [label for label, _ in DEFAULT_TRAINING]
        self.labels = sorted(set(augmented_labels))
        self.model.fit(augmented_texts, augmented_labels)
        self._fitted = True

    def classify(self, text: str) -> ClassificationResult:
        if not self._fitted:
            raise RuntimeError("Classifier is not trained. Call fit_from_samples first.")

        probabilities = self.model.predict_proba([text])[0]
        classes = list(self.model.named_steps["clf"].classes_)
        scores = {label: float(score) for label, score in zip(classes, probabilities)}
        best_label = max(scores, key=scores.get)
        return ClassificationResult(
            label=best_label,
            confidence=scores[best_label],
            scores=scores,
        )

    @staticmethod
    def pretty_label(label: str) -> str:
        return re.sub(r"_+", " ", label).strip().title()
