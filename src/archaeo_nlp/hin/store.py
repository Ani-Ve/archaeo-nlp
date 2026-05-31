"""Load scraped Hindu corpus records from data/hin (and legacy data/vedas)."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from archaeo_nlp.hin.catalog import HinCollection, fetch_catalog


@dataclass
class RecordSummary:
    id: str
    title: str | None
    book: int | None
    hymn: int | None
    char_count: int
    preview: str


class HinCorpusStore:
    def __init__(self, data_dir: Path, legacy_dir: Path | None = None) -> None:
        self.data_dir = data_dir
        self.legacy_dir = legacy_dir
        self._cache: dict[str, list[dict]] = {}
        self._catalog: dict[str, HinCollection] = {}
        catalog_path = data_dir / "catalog.json"
        if catalog_path.exists():
            for item in json.loads(catalog_path.read_text(encoding="utf-8")):
                c = HinCollection(**item)
                self._catalog[c.id] = c

    def list_corpora(self) -> list[dict]:
        ids: set[str] = set(self._catalog)
        for base in (self.data_dir / "raw", (self.legacy_dir / "raw") if self.legacy_dir else None):
            if base and base.exists():
                ids.update(p.name for p in base.iterdir() if p.is_dir())
        out = []
        for cid in sorted(ids):
            records = self.load_corpus(cid)
            meta = self._catalog.get(cid)
            out.append(
                {
                    "id": cid,
                    "name": meta.name if meta else cid.replace("_", " ").title(),
                    "translator": meta.translator if meta else None,
                    "year": meta.year if meta else None,
                    "index_url": meta.index_url if meta else None,
                    "record_count": len(records),
                    "available": len(records) > 0,
                }
            )
        return out

    def _raw_dirs(self, corpus_id: str) -> list[Path]:
        dirs = []
        primary = self.data_dir / "raw" / corpus_id
        if primary.exists():
            dirs.append(primary)
        if self.legacy_dir:
            legacy = self.legacy_dir / "raw" / corpus_id
            if legacy.exists() and legacy not in dirs:
                dirs.append(legacy)
        # legacy rigveda_griffith id vs catalog rigveda
        if corpus_id == "rigveda":
            alt = self.legacy_dir / "raw" / "rigveda_griffith" if self.legacy_dir else None
            if alt and alt.exists():
                dirs.append(alt)
        return dirs

    def load_corpus(self, corpus_id: str) -> list[dict]:
        if corpus_id in self._cache:
            return self._cache[corpus_id]
        seen: set[str] = set()
        records: list[dict] = []
        for raw_dir in self._raw_dirs(corpus_id):
            for path in sorted(raw_dir.glob("*.json")):
                if path.name.startswith("_"):
                    continue
                rec = json.loads(path.read_text(encoding="utf-8"))
                rid = rec.get("id", path.stem)
                if rid in seen:
                    continue
                seen.add(rid)
                records.append(rec)
        records.sort(key=lambda r: r.get("id", ""))
        self._cache[corpus_id] = records
        return records

    def get_record(self, record_id: str) -> dict | None:
        if ":" not in record_id:
            return None
        corpus_id = record_id.split(":", 1)[0]
        for record in self.load_corpus(corpus_id):
            if record.get("id") == record_id:
                return record
        if corpus_id == "rigveda":
            for record in self.load_corpus("rigveda_griffith"):
                if record.get("id") == record_id:
                    return record
        return None

    def search(
        self,
        corpus_id: str,
        *,
        query: str = "",
        book: int | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[RecordSummary], int]:
        records = self.load_corpus(corpus_id)
        q = query.strip().lower()
        filtered = []
        for record in records:
            if book is not None and record.get("book") != book:
                continue
            if q:
                hay = " ".join(
                    str(record.get(k, ""))
                    for k in ("title", "text", "id", "corpus_name")
                ).lower()
                if q not in hay:
                    continue
            filtered.append(record)
        page = filtered[offset : offset + limit]
        summaries = [
            RecordSummary(
                id=r["id"],
                title=r.get("title"),
                book=r.get("book"),
                hymn=r.get("hymn"),
                char_count=r.get("char_count", len(r.get("text", ""))),
                preview=(r.get("text") or "")[:160],
            )
            for r in page
        ]
        return summaries, len(filtered)
