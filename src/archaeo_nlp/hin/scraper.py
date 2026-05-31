"""Scrape the full sacred-texts.com Hinduism (/hin/) section."""

from __future__ import annotations

import io
import json
import logging
import re
import time
import zipfile
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable
from urllib.parse import urlparse

import cloudscraper

from archaeo_nlp.hin.catalog import HinCollection, fetch_catalog
from archaeo_nlp.hin.discovery import discover_html_pages
from archaeo_nlp.vedas.extract import extract_page_text

logger = logging.getLogger(__name__)

DEFAULT_OUTPUT = Path("data/hin")
LEGACY_VEDAS = Path("data/vedas")


@dataclass
class ScrapeStats:
    corpus_id: str
    discovered: int = 0
    scraped: int = 0
    skipped: int = 0
    failed: int = 0
    errors: list[str] = field(default_factory=list)


class HinduCorpusScraper:
    def __init__(
        self,
        output_dir: Path | str = DEFAULT_OUTPUT,
        delay_seconds: float = 0.75,
        timeout_seconds: float = 60.0,
    ) -> None:
        self.output_dir = Path(output_dir)
        self.delay_seconds = delay_seconds
        self.timeout = timeout_seconds
        self.session = cloudscraper.create_scraper(
            browser={"browser": "chrome", "platform": "darwin", "mobile": False}
        )
        self.catalog_path = self.output_dir / "catalog.json"

    def fetch(self, url: str) -> str:
        resp = self.session.get(url, timeout=self.timeout)
        resp.raise_for_status()
        return resp.text

    def fetch_bytes(self, url: str) -> bytes:
        resp = self.session.get(url, timeout=self.timeout)
        resp.raise_for_status()
        return resp.content

    def load_catalog(self, refresh: bool = False) -> list[HinCollection]:
        if refresh or not self.catalog_path.exists():
            return fetch_catalog(self.catalog_path)
        raw = json.loads(self.catalog_path.read_text(encoding="utf-8"))
        return [HinCollection(**item) for item in raw]

    def discover_collection(self, collection: HinCollection) -> list[str]:
        if collection.zip_url:
            return []
        return discover_html_pages(
            self.fetch,
            collection.index_url,
            delay=self.delay_seconds,
        )

    def _checkpoint_path(self, corpus_id: str) -> Path:
        return self.output_dir / "checkpoints" / f"{corpus_id}.json"

    def _load_checkpoint(self, corpus_id: str) -> set[str]:
        path = self._checkpoint_path(corpus_id)
        if not path.exists():
            return set()
        return set(json.loads(path.read_text(encoding="utf-8")).get("done_urls", []))

    def _save_checkpoint(self, corpus_id: str, done: set[str]) -> None:
        path = self._checkpoint_path(corpus_id)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps({"done_urls": sorted(done)}, indent=2),
            encoding="utf-8",
        )

    def _slug_from_url(self, url: str) -> str:
        return urlparse(url).path.rsplit("/", 1)[-1].replace(".htm", "")

    def _record_id(self, collection_id: str, slug: str) -> str:
        return f"{collection_id}:{slug}"

    def scrape_zip_collection(
        self,
        collection: HinCollection,
        *,
        resume: bool = True,
    ) -> ScrapeStats:
        stats = ScrapeStats(corpus_id=collection.id)
        if not collection.zip_url:
            return stats

        raw_dir = self.output_dir / "raw" / collection.id
        raw_dir.mkdir(parents=True, exist_ok=True)
        marker = raw_dir / "_zip_done.json"
        if resume and marker.exists():
            stats.skipped = 1
            stats.discovered = 1
            return stats

        try:
            data = self.fetch_bytes(collection.zip_url)
            time.sleep(self.delay_seconds)
            records: list[dict] = []
            with zipfile.ZipFile(io.BytesIO(data)) as zf:
                for name in sorted(zf.namelist()):
                    if not name.lower().endswith((".txt", ".htm", ".html")):
                        continue
                    text = zf.read(name).decode("utf-8", errors="replace").strip()
                    if len(text) < 80:
                        continue
                    slug = re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")
                    record = {
                        "id": self._record_id(collection.id, slug),
                        "corpus_id": collection.id,
                        "corpus_name": collection.name,
                        "translator": collection.translator,
                        "year": collection.year,
                        "title": name,
                        "book": None,
                        "hymn": None,
                        "section": slug,
                        "text": text,
                        "line_count": len(text.splitlines()),
                        "char_count": len(text),
                        "source_url": collection.zip_url,
                        "scraped_at": datetime.now(timezone.utc).isoformat(),
                    }
                    records.append(record)
                    (raw_dir / f"{slug}.json").write_text(
                        json.dumps(record, ensure_ascii=False, indent=2),
                        encoding="utf-8",
                    )

            stats.discovered = len(records)
            stats.scraped = len(records)
            marker.write_text(
                json.dumps({"files": len(records), "zip": collection.zip_url}),
                encoding="utf-8",
            )
            self._write_corpus_outputs(collection.id, records)
        except Exception as exc:
            stats.failed = 1
            stats.errors.append(str(exc))
            logger.error("zip scrape %s: %s", collection.id, exc)
        return stats

    def scrape_collection(
        self,
        collection: HinCollection,
        *,
        limit: int | None = None,
        resume: bool = True,
        discover_only: bool = False,
    ) -> ScrapeStats:
        if collection.zip_url:
            return self.scrape_zip_collection(collection, resume=resume)

        stats = ScrapeStats(corpus_id=collection.id)
        urls = self.discover_collection(collection)
        stats.discovered = len(urls)
        if limit is not None:
            urls = urls[:limit]

        if discover_only:
            out = self.output_dir / "manifests" / f"{collection.id}_urls.json"
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(json.dumps(urls, indent=2), encoding="utf-8")
            return stats

        done = self._load_checkpoint(collection.id) if resume else set()
        raw_dir = self.output_dir / "raw" / collection.id
        raw_dir.mkdir(parents=True, exist_ok=True)

        for url in urls:
            if url in done:
                stats.skipped += 1
                continue
            slug = self._slug_from_url(url)
            try:
                html = self.fetch(url)
                extracted = extract_page_text(html, url)
                if not extracted["text"]:
                    stats.skipped += 1
                    done.add(url)
                    continue
                record = {
                    "id": self._record_id(collection.id, slug),
                    "corpus_id": collection.id,
                    "corpus_name": collection.name,
                    "translator": collection.translator,
                    "year": collection.year,
                    "title": extracted["title"],
                    "book": None,
                    "hymn": None,
                    "section": slug,
                    "text": extracted["text"],
                    "line_count": len(extracted["lines"]),
                    "char_count": len(extracted["text"]),
                    "source_url": url,
                    "scraped_at": datetime.now(timezone.utc).isoformat(),
                }
                (raw_dir / f"{slug}.json").write_text(
                    json.dumps(record, ensure_ascii=False, indent=2),
                    encoding="utf-8",
                )
                done.add(url)
                stats.scraped += 1
                if stats.scraped % 50 == 0:
                    self._save_checkpoint(collection.id, done)
                    logger.info("%s: %d pages scraped", collection.id, stats.scraped)
            except Exception as exc:
                stats.failed += 1
                stats.errors.append(f"{url}: {exc}")
            time.sleep(self.delay_seconds)

        self._save_checkpoint(collection.id, done)
        self._write_corpus_outputs(collection.id)
        return stats

    def _load_records_from_raw(self, corpus_id: str) -> list[dict]:
        raw_dir = self.output_dir / "raw" / corpus_id
        if not raw_dir.exists():
            return []
        records = []
        for path in sorted(raw_dir.glob("*.json")):
            if path.name.startswith("_"):
                continue
            records.append(json.loads(path.read_text(encoding="utf-8")))
        records.sort(key=lambda r: r.get("id", ""))
        return records

    def _write_corpus_outputs(
        self, corpus_id: str, records: list[dict] | None = None
    ) -> None:
        records = records or self._load_records_from_raw(corpus_id)
        if not records:
            return
        out_dir = self.output_dir / "corpora" / corpus_id
        out_dir.mkdir(parents=True, exist_ok=True)
        jsonl = out_dir / f"{corpus_id}.jsonl"
        with jsonl.open("w", encoding="utf-8") as fh:
            for rec in records:
                fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
        txt = out_dir / f"{corpus_id}.txt"
        with txt.open("w", encoding="utf-8") as fh:
            for rec in records:
                fh.write(f"=== {rec['id']} | {rec.get('title') or ''} ===\n")
                fh.write(rec["text"])
                fh.write("\n\n")

    def scrape_all(
        self,
        collection_ids: Iterable[str] | None = None,
        *,
        skip_ids: Iterable[str] | None = None,
        limit: int | None = None,
        resume: bool = True,
        discover_only: bool = False,
        refresh_catalog: bool = False,
    ) -> list[ScrapeStats]:
        catalog = self.load_catalog(refresh=refresh_catalog)
        skip = set(skip_ids or [])
        if collection_ids:
            wanted = set(collection_ids)
            catalog = [c for c in catalog if c.id in wanted]
        else:
            catalog = [c for c in catalog if c.id not in skip]

        all_stats: list[ScrapeStats] = []
        combined: list[dict] = []

        for collection in catalog:
            logger.info("Collection: %s (%s)", collection.name, collection.id)
            stats = self.scrape_collection(
                collection,
                limit=limit,
                resume=resume,
                discover_only=discover_only,
            )
            all_stats.append(stats)
            combined.extend(self._load_records_from_raw(collection.id))

        if combined and not discover_only:
            self._write_combined(combined)
        self._write_manifest(all_stats)
        return all_stats

    def _write_combined(self, records: list[dict]) -> None:
        self.output_dir.mkdir(parents=True, exist_ok=True)
        jsonl = self.output_dir / "hin_corpus.jsonl"
        with jsonl.open("w", encoding="utf-8") as fh:
            for rec in records:
                fh.write(json.dumps(rec, ensure_ascii=False) + "\n")

    def _write_manifest(self, stats: list[ScrapeStats]) -> None:
        manifest = {
            "source": "/hin/index.htm",
            "scraped_at": datetime.now(timezone.utc).isoformat(),
            "collections": [asdict(s) for s in stats],
        }
        (self.output_dir / "manifest.json").write_text(
            json.dumps(manifest, indent=2),
            encoding="utf-8",
        )

    def import_legacy_vedas(self) -> int:
        """Copy already-scraped data/vedas/raw into data/hin/raw."""
        if not LEGACY_VEDAS.exists():
            return 0
        imported = 0
        legacy_raw = LEGACY_VEDAS / "raw"
        if not legacy_raw.exists():
            return 0
        for corpus_dir in legacy_raw.iterdir():
            if not corpus_dir.is_dir():
                continue
            target = self.output_dir / "raw" / corpus_dir.name
            target.mkdir(parents=True, exist_ok=True)
            for path in corpus_dir.glob("*.json"):
                dest = target / path.name
                if not dest.exists():
                    dest.write_text(path.read_text(encoding="utf-8"), encoding="utf-8")
                    imported += 1
            self._write_corpus_outputs(corpus_dir.name)
        return imported


def scrape_hindu_corpus(**kwargs) -> list[ScrapeStats]:
    scraper = HinduCorpusScraper(
        output_dir=kwargs.pop("output_dir", DEFAULT_OUTPUT),
        delay_seconds=kwargs.pop("delay", 0.75),
    )
    if kwargs.pop("import_legacy", True):
        n = scraper.import_legacy_vedas()
        if n:
            logger.info("Imported %d legacy veda files into data/hin", n)
    return scraper.scrape_all(**kwargs)
