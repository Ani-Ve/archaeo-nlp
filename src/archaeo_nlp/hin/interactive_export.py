"""Build a single interactive text file with corpus text, places, and archaeology."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from archaeo_nlp.hin.store import HinCorpusStore
from archaeo_nlp.places import PlacesGazetteer, ResolvedLocation
from archaeo_nlp.place_extractor import PlaceExtractor, PlaceMention

ROOT = Path(__file__).resolve().parents[3]
DEFAULT_DATA = ROOT / "data" / "hin"
DEFAULT_LEGACY = ROOT / "data" / "vedas"
DEFAULT_GAZETTEER = ROOT / "data" / "places" / "gazetteer.json"
DEFAULT_OUTPUT = DEFAULT_DATA / "interactive_corpus.txt"
DEFAULT_GLOSSARY = DEFAULT_DATA / "interactive_places_glossary.txt"
STATE_FILE = DEFAULT_DATA / ".interactive_export_state.json"


@dataclass
class ExportStats:
    records_written: int = 0
    records_skipped: int = 0
    places_in_passages: int = 0
    unique_places: int = 0


def _format_mention(mention: PlaceMention) -> str:
    if mention.resolved:
        return _format_location(mention.resolved)
    return (
        f"  As written in text: {mention.matched_text}\n"
        f"  Modern name: (not in gazetteer yet — add to data/places/)\n"
        f"  Detection source: {mention.source}\n"
    )


def _format_location(loc: ResolvedLocation) -> str:
    arch = loc.archaeology or {}
    sites = ", ".join(arch.get("notable_sites") or []) or "—"
    findings = "; ".join(arch.get("findings") or []) or "—"
    dating = arch.get("dating") or "—"
    periods = ", ".join(loc.periods) or "—"
    modern_alt = ", ".join(loc.modern_names) or "—"
    lines = [
        f"  As written in text: {loc.matched_text}",
        f"  Ancient / traditional name: {loc.ancient_name}",
        f"  Modern name: {loc.modern_name}",
        f"  Also known today as: {modern_alt}",
        f"  Region: {loc.region}",
        f"  Country: {loc.country}",
        f"  Periods: {periods}",
        f"  Mapping confidence: {loc.confidence.replace('_', ' ')}",
        f"  Archaeology — summary: {arch.get('summary') or '—'}",
        f"  Archaeology — notable sites: {sites}",
        f"  Archaeology — findings: {findings}",
        f"  Archaeology — dating: {dating}",
    ]
    return "\n".join(lines)


def _format_glossary_entry(loc: ResolvedLocation) -> str:
    arch = loc.archaeology or {}
    return (
        f"\n{'=' * 72}\n"
        f"PLACE ID: {loc.place_id}\n"
        f"Ancient names: {', '.join([loc.ancient_name])}\n"
        f"Modern name: {loc.modern_name}\n"
        f"Region: {loc.region} | {loc.country}\n"
        f"Archaeology: {arch.get('summary') or '—'}\n"
        f"Sites: {', '.join(arch.get('notable_sites') or [])}\n"
        f"Dating: {arch.get('dating') or '—'}\n"
    )


def _record_block(record: dict, mentions: list[PlaceMention], index: int) -> str:
    header = [
        "\n" + "#" * 78,
        f"# PASSAGE {index:05d}",
        f"# ID: {record.get('id', '')}",
        f"# CORPUS: {record.get('corpus_name') or record.get('corpus_id', '')}",
    ]
    if record.get("translator"):
        header.append(f"# TRANSLATOR: {record['translator']}")
    if record.get("year"):
        header.append(f"# YEAR: {record['year']}")
    if record.get("title"):
        header.append(f"# TITLE: {record['title']}")
    if record.get("book") is not None:
        header.append(f"# BOOK: {record['book']}")
    if record.get("hymn") is not None:
        header.append(f"# HYMN: {record['hymn']}")
    if record.get("source_url"):
        header.append(f"# SOURCE: {record['source_url']}")
    header.append("#" * 78)

    body = ["\n--- SACRED TEXT ---\n", record.get("text") or "(empty)"]

    body.append("\n--- PLACES & ARCHAEOLOGY IN THIS PASSAGE ---\n")
    if mentions:
        for i, m in enumerate(mentions, 1):
            body.append(f"\n[Place {i}]\n")
            body.append(_format_mention(m))
        body.append("")
    else:
        body.append("(No place names detected in this passage.)\n")

    return "\n".join(header) + "\n" + "\n".join(body)


def _load_state(path: Path) -> set[str]:
    if not path.exists():
        return set()
    return set(json.loads(path.read_text(encoding="utf-8")).get("exported_ids", []))


def _save_state(path: Path, exported_ids: set[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(
            {
                "exported_ids": sorted(exported_ids),
                "updated_at": datetime.now(timezone.utc).isoformat(),
            },
            indent=2,
        ),
        encoding="utf-8",
    )


def build_interactive_corpus(
    *,
    output_path: Path = DEFAULT_OUTPUT,
    glossary_path: Path = DEFAULT_GLOSSARY,
    data_dir: Path = DEFAULT_DATA,
    legacy_dir: Path = DEFAULT_LEGACY,
    gazetteer_path: Path = DEFAULT_GAZETTEER,
    append: bool = False,
    rebuild: bool = False,
) -> ExportStats:
    store = HinCorpusStore(data_dir, legacy_dir)
    gazetteer = PlacesGazetteer(gazetteer_path)
    place_extractor = PlaceExtractor()
    stats = ExportStats()

    exported_ids = set() if rebuild else _load_state(STATE_FILE)
    unique_places: dict[str, ResolvedLocation] = {}
    unmapped_forms: dict[str, int] = {}

    if rebuild or not append:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        intro = (
            "INTERACTIVE HINDU CORPUS\n"
            "Sacred texts with ancient place names, modern equivalents, and archaeology.\n"
            f"Generated: {datetime.now(timezone.utc).isoformat()}\n"
            "Search this file for: PASSAGE, PLACE ID, Modern name, Archaeology\n"
            "=" * 78 + "\n"
        )
        output_path.write_text(intro, encoding="utf-8")
        exported_ids = set()

    all_records: list[dict] = []
    for corpus in store.list_corpora():
        if not corpus["available"]:
            continue
        all_records.extend(store.load_corpus(corpus["id"]))
    all_records.sort(key=lambda r: (r.get("corpus_id", ""), r.get("id", "")))
    seen_ids: set[str] = set()
    deduped: list[dict] = []
    for record in all_records:
        rid = record.get("id") or ""
        if rid and rid in seen_ids:
            continue
        if rid:
            seen_ids.add(rid)
        deduped.append(record)
    all_records = deduped

    mode = "a" if append and output_path.exists() else "w"
    if mode == "w" and not rebuild and append:
        mode = "a"

    passage_index = len(exported_ids) + 1
    with output_path.open(mode, encoding="utf-8") as out:
        if mode == "a" and append:
            out.write(
                f"\n\n{'=' * 78}\n"
                f"# APPEND RUN {datetime.now(timezone.utc).isoformat()}\n"
                f"{'=' * 78}\n"
            )
        for record in all_records:
            rid = record.get("id") or ""
            if rid in exported_ids:
                stats.records_skipped += 1
                continue
            text = record.get("text") or ""
            mentions = place_extractor.extract_all(text)
            for m in mentions:
                stats.places_in_passages += 1
                if m.resolved:
                    unique_places.setdefault(m.resolved.place_id, m.resolved)
                else:
                    key = m.matched_text.lower()
                    unmapped_forms[key] = unmapped_forms.get(key, 0) + 1
            out.write(_record_block(record, mentions, passage_index))
            exported_ids.add(rid)
            stats.records_written += 1
            passage_index += 1

    stats.unique_places = len(unique_places)
    _save_state(STATE_FILE, exported_ids)

    glossary_lines = [
        "MASTER PLACE GLOSSARY",
        "Ancient / traditional names → modern names, with archaeological notes.",
        f"Updated: {datetime.now(timezone.utc).isoformat()}",
        f"Places mentioned in scraped passages: {stats.unique_places}",
        "",
        "PART A — PLACES FOUND IN YOUR CORPUS TEXT",
        "-" * 72,
    ]
    for pid in sorted(unique_places):
        glossary_lines.append(_format_glossary_entry(unique_places[pid]).strip())

    glossary_lines.extend(
        [
            "",
            "PART A2 — UNMAPPED FORMS (mentioned in text, not in gazetteer)",
            "-" * 72,
        ]
    )
    for form, count in sorted(unmapped_forms.items(), key=lambda x: -x[1])[:500]:
        glossary_lines.append(f"\n  {form}  (mentioned {count} times)")

    glossary_lines.extend(
        [
            "",
            "PART B — FULL GAZETTEER (all mapped ancient names)",
            "-" * 72,
        ]
    )
    for entry in gazetteer.entries:
        loc = ResolvedLocation(
            place_id=entry["id"],
            matched_text=entry["ancient_names"][0],
            ancient_name=entry["ancient_names"][0],
            modern_name=entry["modern_name"],
            modern_names=entry.get("modern_names", []),
            region=entry.get("region", ""),
            country=entry.get("country", ""),
            periods=entry.get("periods", []),
            confidence=entry.get("confidence", "unknown"),
            start=0,
            end=0,
            archaeology=entry.get("archaeology", {}),
        )
        glossary_lines.append(_format_glossary_entry(loc).strip())

    glossary_path.write_text("\n".join(glossary_lines) + "\n", encoding="utf-8")

    return stats
