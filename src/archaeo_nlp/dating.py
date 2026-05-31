from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class DateMention:
    raw: str
    kind: str
    value: float | None
    unit: str | None
    start: int
    end: int


DATE_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    (
        "radiocarbon",
        re.compile(
            r"\b(\d{1,5}(?:,\d{3})*(?:\.\d+)?)\s*(?:±\s*\d+)?\s*(?:cal\s*)?(?:BP|bp)\b"
        ),
    ),
    (
        "bce",
        re.compile(r"\b(\d{1,4}(?:,\d{3})*(?:\.\d+)?)\s*(?:BCE|BC)\b", re.IGNORECASE),
    ),
    (
        "ce",
        re.compile(r"\b(?:circa|c\.?\s*)?(\d{1,4}(?:,\d{3})*(?:\.\d+)?)\s*(?:CE|AD)\b", re.IGNORECASE),
    ),
    (
        "century",
        re.compile(r"\b(\d{1,2})(?:st|nd|rd|th)\s+century\b", re.IGNORECASE),
    ),
    (
        "ka",
        re.compile(r"\b(\d+(?:\.\d+)?)\s*ka\b", re.IGNORECASE),
    ),
]


def _parse_number(raw: str) -> float:
    return float(raw.replace(",", ""))


def extract_dates(text: str) -> list[DateMention]:
    mentions: list[DateMention] = []
    for kind, pattern in DATE_PATTERNS:
        for match in pattern.finditer(text):
            raw = match.group(0)
            number_raw = match.group(1)
            value = _parse_number(number_raw)
            unit = None
            if kind == "radiocarbon":
                unit = "cal_bp" if "cal" in raw.lower() else "bp"
            elif kind == "bce":
                unit = "bce"
            elif kind == "ce":
                unit = "ce"
            elif kind == "century":
                unit = "century"
            elif kind == "ka":
                unit = "ka"
            mentions.append(
                DateMention(
                    raw=raw,
                    kind=kind,
                    value=value,
                    unit=unit,
                    start=match.start(),
                    end=match.end(),
                )
            )
    return sorted(mentions, key=lambda item: item.start)
