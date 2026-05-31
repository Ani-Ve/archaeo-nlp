"""Crawl sacred-texts.com Veda translations and write NLP-ready corpora."""

from __future__ import annotations

import json
import logging
import re
import time
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable
from urllib.parse import urljoin, urlparse

import cloudscraper
from bs4 import BeautifulSoup

from archaeo_nlp.vedas.corpora import BASE, CORPUS_BY_ID, VEDA_CORPORA, VedaCorpus
from archaeo_nlp.vedas.extract import extract_page_text, make_record_id, parse_location

logger = logging.getLogger(__name__)

DEFAULT_OUTPUT = Path("data/vedas")
INDEX_PATH = "/hin/index.htm"


@dataclass
class ScrapeStats:
    corpus_id: str
    discovered: int = 0
    scraped: int = 0
    skipped: int = 0
    failed: int = 0
    errors: list[str] = field(default_factory=list)


class VedaScraper:
    def __init__(
        self,
        output_dir: Path | str = DEFAULT_OUTPUT,
        delay_seconds: float = 0.75,
        timeout_seconds: float = 45.0,
    ) -> None:
        self.output_dir = Path(output_dir)
        self.delay_seconds = delay_seconds
        self.timeout = timeout_seconds
        self.session = cloudscraper.create_scraper(
            browser={"browser": "chrome", "platform": "darwin", "mobile": False}
        )

    def fetch(self, url: str) -> str:
        resp = self.session.get(url, timeout=self.timeout)
        resp.raise_for_status()
        return resp.text

    def discover_pages(self, corpus: VedaCorpus) -> list[str]:
        """Collect content URLs from index/TOC pages only (no per-hymn crawling)."""
        prefix = self._corpus_path_prefix(corpus)
        hub_urls: list[str] = [corpus.index_url]
        hub_urls.extend(urljoin(BASE, p) for p in corpus.seed_paths)

        content: set[str] = set()
        visited_hubs: set[str] = set()
        queue = list(dict.fromkeys(hub_urls))

        # Secondary TOC pages (e.g. wyv/wyvtoc.htm) may link to more hubs, not hymns.
        hub_pattern = re.compile(
            r"(?:index|toc|contents|book|san|errata|pref|title|tp)\.htm$|"
            r"/rvi\d+\.htm$|/avbook\d+\.htm$|/yv\d+\.htm$",
            re.I,
        )

        while queue:
            url = queue.pop(0)
            if url in visited_hubs:
                continue
            visited_hubs.add(url)

            try:
                html = self.fetch(url)
            except Exception as exc:
                logger.warning("discover failed %s: %s", url, exc)
                continue

            time.sleep(self.delay_seconds)
            soup = BeautifulSoup(html, "lxml")
            for link in self._links_from_page(soup, url):
                if not link.startswith(BASE):
                    continue
                path = urlparse(link).path
                if prefix and prefix not in path:
                    continue
                if corpus.page_pattern.search(path):
                    content.add(link)
                elif path.endswith(".htm") and hub_pattern.search(path):
                    if link not in visited_hubs:
                        queue.append(link)

        return sorted(content)

    @staticmethod
    def _corpus_path_prefix(corpus: VedaCorpus) -> str:
        path = urlparse(corpus.index_url).path
        # e.g. /hin/rigveda/index.htm -> /hin/rigveda/
        parts = path.split("/")
        if len(parts) >= 3:
            return "/".join(parts[:-1]) + "/"
        return "/hin/"

    @staticmethod
    def _links_from_page(soup: BeautifulSoup, base_url: str) -> list[str]:
        out: list[str] = []
        for a in soup.find_all("a", href=True):
            href = a["href"].strip()
            if not href or href.startswith("#"):
                continue
            out.append(urljoin(base_url, href))
        return out

    def _checkpoint_path(self, corpus_id: str) -> Path:
        return self.output_dir / "checkpoints" / f"{corpus_id}.json"

    def _load_checkpoint(self, corpus_id: str) -> set[str]:
        path = self._checkpoint_path(corpus_id)
        if not path.exists():
            return set()
        data = json.loads(path.read_text(encoding="utf-8"))
        return set(data.get("done_urls", []))

    def _save_checkpoint(self, corpus_id: str, done_urls: set[str]) -> None:
        path = self._checkpoint_path(corpus_id)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps({"done_urls": sorted(done_urls)}, indent=2),
            encoding="utf-8",
        )

    def scrape_corpus(
        self,
        corpus: VedaCorpus,
        *,
        limit: int | None = None,
        resume: bool = True,
        discover_only: bool = False,
    ) -> ScrapeStats:
        stats = ScrapeStats(corpus_id=corpus.id)
        urls = self.discover_pages(corpus)
        stats.discovered = len(urls)

        if limit is not None:
            urls = urls[:limit]

        if discover_only:
            manifest_path = self.output_dir / "manifests" / f"{corpus.id}_urls.json"
            manifest_path.parent.mkdir(parents=True, exist_ok=True)
            manifest_path.write_text(json.dumps(urls, indent=2), encoding="utf-8")
            logger.info("%s: discovered %d URLs (discover-only)", corpus.id, len(urls))
            return stats

        done = self._load_checkpoint(corpus.id) if resume else set()
        records: list[dict] = []
        raw_dir = self.output_dir / "raw" / corpus.id
        raw_dir.mkdir(parents=True, exist_ok=True)

        for url in urls:
            if url in done:
                stats.skipped += 1
                continue
            try:
                html = self.fetch(url)
                extracted = extract_page_text(html, url)
                if not extracted["text"]:
                    stats.skipped += 1
                    done.add(url)
                    continue

                loc = parse_location(url, corpus.id)
                record = {
                    "id": make_record_id(corpus.id, url, loc),
                    "corpus_id": corpus.id,
                    "corpus_name": corpus.name,
                    "translator": corpus.translator,
                    "year": corpus.year,
                    "title": extracted["title"],
                    "book": loc.get("book"),
                    "hymn": loc.get("hymn"),
                    "section": loc.get("section"),
                    "text": extracted["text"],
                    "line_count": len(extracted["lines"]),
                    "char_count": len(extracted["text"]),
                    "source_url": url,
                    "scraped_at": datetime.now(timezone.utc).isoformat(),
                }
                records.append(record)

                slug = urlparse(url).path.rsplit("/", 1)[-1].replace(".htm", "")
                (raw_dir / f"{slug}.json").write_text(
                    json.dumps(record, ensure_ascii=False, indent=2),
                    encoding="utf-8",
                )
                done.add(url)
                stats.scraped += 1
                if stats.scraped % 25 == 0:
                    self._save_checkpoint(corpus.id, done)
                    logger.info("%s: %d/%d pages", corpus.id, stats.scraped, len(urls))
            except Exception as exc:
                stats.failed += 1
                msg = f"{url}: {exc}"
                stats.errors.append(msg)
                logger.error(msg)
            time.sleep(self.delay_seconds)

        self._save_checkpoint(corpus.id, done)
        self._write_corpus_outputs(corpus)
        return stats

    def _load_records_from_raw(self, corpus_id: str) -> list[dict]:
        raw_dir = self.output_dir / "raw" / corpus_id
        if not raw_dir.exists():
            return []
        records: list[dict] = []
        for path in sorted(raw_dir.glob("*.json")):
            records.append(json.loads(path.read_text(encoding="utf-8")))
        records.sort(key=lambda r: r.get("id", ""))
        return records

    def _write_corpus_outputs(self, corpus: VedaCorpus) -> None:
        records = self._load_records_from_raw(corpus.id)
        if not records:
            return
        corpus_dir = self.output_dir / "corpora" / corpus.id
        corpus_dir.mkdir(parents=True, exist_ok=True)

        jsonl_path = corpus_dir / f"{corpus.id}.jsonl"
        with jsonl_path.open("w", encoding="utf-8") as fh:
            for rec in records:
                fh.write(json.dumps(rec, ensure_ascii=False) + "\n")

        txt_path = corpus_dir / f"{corpus.id}.txt"
        with txt_path.open("w", encoding="utf-8") as fh:
            for rec in records:
                header = f"=== {rec['id']} | {rec.get('title') or ''} ==="
                fh.write(header + "\n")
                fh.write(rec["text"])
                fh.write("\n\n")

    def scrape_all(
        self,
        corpus_ids: Iterable[str] | None = None,
        **kwargs,
    ) -> list[ScrapeStats]:
        ids = list(corpus_ids) if corpus_ids else [c.id for c in VEDA_CORPORA]
        all_stats: list[ScrapeStats] = []
        combined: list[dict] = []

        for cid in ids:
            corpus = CORPUS_BY_ID.get(cid)
            if not corpus:
                raise ValueError(f"Unknown corpus id: {cid}")
            logger.info("Scraping corpus: %s (%s)", corpus.name, corpus.id)
            stats = self.scrape_corpus(corpus, **kwargs)
            all_stats.append(stats)
            combined.extend(self._load_records_from_raw(corpus.id))

        if combined:
            self._write_combined_corpus(combined)
        self._write_manifest(all_stats)
        return all_stats

    def _write_combined_corpus(self, records: list[dict]) -> None:
        out = self.output_dir
        out.mkdir(parents=True, exist_ok=True)
        jsonl = out / "vedas_corpus.jsonl"
        with jsonl.open("w", encoding="utf-8") as fh:
            for rec in records:
                fh.write(json.dumps(rec, ensure_ascii=False) + "\n")

        txt = out / "vedas_corpus.txt"
        with txt.open("w", encoding="utf-8") as fh:
            for rec in records:
                fh.write(f"=== {rec['id']} ===\n{rec['text']}\n\n")

    def _write_manifest(self, stats: list[ScrapeStats]) -> None:
        manifest = {
            "source": INDEX_PATH,
            "base_url": BASE,
            "scraped_at": datetime.now(timezone.utc).isoformat(),
            "corpora": [asdict(s) for s in stats],
        }
        path = self.output_dir / "manifest.json"
        path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")


def scrape_vedas(
    output_dir: Path | str = DEFAULT_OUTPUT,
    corpus_ids: Iterable[str] | None = None,
    limit: int | None = None,
    resume: bool = True,
    delay: float = 0.75,
    discover_only: bool = False,
) -> list[ScrapeStats]:
    scraper = VedaScraper(output_dir=output_dir, delay_seconds=delay)
    return scraper.scrape_all(
        corpus_ids=corpus_ids,
        limit=limit,
        resume=resume,
        discover_only=discover_only,
    )
