"""Load scraped Veda records from data/vedas for the web UI."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from archaeo_nlp.vedas.corpora import CORPUS_BY_ID, VedaCorpus


@dataclass
class VedaRecordSummary:
    id: str
    title: str | None
    book: int | None
    hymn: int | None
    char_count: int
    preview: str


class VedaCorpusStore:
    def __init__(self, data_dir: Path) -> None:
        self.data_dir = data_dir
        self._cache: dict[str, list[dict]] = {}

    def list_corpora(self) -> list[dict]:
        out: list[dict] = []
        for corpus in CORPUS_BY_ID.values():
            records = self.load_corpus(corpus.id)
            out.append(
                {
                    "id": corpus.id,
                    "name": corpus.name,
                    "translator": corpus.translator,
                    "year": corpus.year,
                    "index_url": corpus.index_url,
                    "record_count": len(records),
                    "available": len(records) > 0,
                }
            )
        return out

    def load_corpus(self, corpus_id: str) -> list[dict]:
        if corpus_id in self._cache:
            return self._cache[corpus_id]

        records: list[dict] = []
        jsonl = self.data_dir / "corpora" / corpus_id / f"{corpus_id}.jsonl"
        if jsonl.exists():
            with jsonl.open(encoding="utf-8") as handle:
                for line in handle:
                    line = line.strip()
                    if line:
                        records.append(json.loads(line))
        else:
            raw_dir = self.data_dir / "raw" / corpus_id
            if raw_dir.exists():
                for path in sorted(raw_dir.glob("*.json")):
                    records.append(json.loads(path.read_text(encoding="utf-8")))

        records.sort(
            key=lambda r: (
                r.get("book") is None,
                r.get("book") or 0,
                r.get("hymn") is None,
                r.get("hymn") or 0,
                r.get("id", ""),
            )
        )
        self._cache[corpus_id] = records
        return records

    def get_record(self, record_id: str) -> dict | None:
        if ":" not in record_id:
            return None
        corpus_id = record_id.split(":", 1)[0]
        for record in self.load_corpus(corpus_id):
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
    ) -> tuple[list[VedaRecordSummary], int]:
        records = self.load_corpus(corpus_id)
        q = query.strip().lower()

        filtered: list[dict] = []
        for record in records:
            if book is not None and record.get("book") != book:
                continue
            if q:
                haystack = " ".join(
                    str(record.get(k, ""))
                    for k in ("title", "text", "id", "corpus_name")
                ).lower()
                if q not in haystack:
                    continue
            filtered.append(record)

        total = len(filtered)
        page = filtered[offset : offset + limit]
        summaries = [
            VedaRecordSummary(
                id=r["id"],
                title=r.get("title"),
                book=r.get("book"),
                hymn=r.get("hymn"),
                char_count=r.get("char_count", len(r.get("text", ""))),
                preview=(r.get("text") or "")[:160],
            )
            for r in page
        ]
        return summaries, total

    def corpus_meta(self, corpus_id: str) -> VedaCorpus | None:
        return CORPUS_BY_ID.get(corpus_id)
