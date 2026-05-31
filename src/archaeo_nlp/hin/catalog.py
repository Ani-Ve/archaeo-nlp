"""Build a catalog of Hindu texts from sacred-texts.com/hin/index.htm."""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass
from pathlib import Path
from urllib.parse import urljoin, urlparse

import cloudscraper
from bs4 import BeautifulSoup

BASE = "https://www.sacred-texts.com"
HIN_INDEX = f"{BASE}/hin/index.htm"

SKIP_PATHS = {
    "/hin/index.htm",
    "/hin/ii.htm",
}

# Collections delivered as a single zip (not HTML chapters)
ZIP_COLLECTIONS = {
    "maha_ganguli": {
        "index_url": f"{BASE}/hin/maha/index.htm",
        "zip_url": f"{BASE}/hin/maha/mahatxt.zip",
        "name": "Mahabharata (Ganguli)",
        "translator": "Kisari Mohan Ganguli",
        "year": 1896,
    },
}


@dataclass(frozen=True)
class HinCollection:
    id: str
    name: str
    index_url: str
    path_prefix: str
    translator: str | None = None
    year: int | None = None
    zip_url: str | None = None


def _collection_id(path: str, title: str) -> str:
    parts = path.strip("/").split("/")
    if len(parts) >= 2 and parts[0] == "hin":
        slug = parts[1]
    else:
        slug = parts[-1].replace(".htm", "")
    slug = re.sub(r"[^a-z0-9]+", "_", slug.lower()).strip("_")
    if slug in ("index", "hin"):
        slug = re.sub(r"[^a-z0-9]+", "_", title.lower())[:40].strip("_") or "text"
    return slug


def _path_prefix(index_url: str) -> str:
    path = urlparse(index_url).path
    if path.count("/") >= 3:
        return path.rsplit("/", 1)[0] + "/"
    return "/hin/"


def _parse_year(title: str) -> int | None:
    m = re.search(r"\[(\d{4})(?:\s*[-–]\s*(\d{4}))?\]", title)
    if m:
        return int(m.group(2) or m.group(1))
    return None


def build_catalog_from_index(html: str, index_url: str = HIN_INDEX) -> list[HinCollection]:
    soup = BeautifulSoup(html, "lxml")
    seen_urls: set[str] = set()
    collections: list[HinCollection] = []

    for entry in ZIP_COLLECTIONS.values():
        cid = "maha_ganguli"
        collections.append(
            HinCollection(
                id=cid,
                name=entry["name"],
                index_url=entry["index_url"],
                path_prefix="/hin/maha/",
                translator=entry["translator"],
                year=entry["year"],
                zip_url=entry["zip_url"],
            )
        )
        seen_urls.add(entry["index_url"])
        seen_urls.add(entry["zip_url"])

    for anchor in soup.find_all("a", href=True):
        href = anchor["href"].strip()
        if not href or href.startswith("#"):
            continue
        full = urljoin(index_url, href)
        if not full.startswith(f"{BASE}/hin") or not full.endswith(".htm"):
            continue
        path = urlparse(full).path
        if path in SKIP_PATHS or full in seen_urls:
            continue
        title = " ".join((anchor.get_text() or "").split())
        if len(title) < 4:
            continue
        # Skip fragment-only duplicate anchors
        if title.lower() in ("hinduism", "sacred texts", "home", "index"):
            if path == "/hin/index.htm":
                continue
        seen_urls.add(full)
        cid = _collection_id(path, title)
        # Disambiguate duplicate ids
        existing = {c.id for c in collections}
        base_id = cid
        n = 2
        while cid in existing:
            cid = f"{base_id}_{n}"
            n += 1
        collections.append(
            HinCollection(
                id=cid,
                name=title[:160],
                index_url=full,
                path_prefix=_path_prefix(full),
                translator=None,
                year=_parse_year(title),
            )
        )

    return sorted(collections, key=lambda c: c.id)


def fetch_catalog(cache_path: Path | None = None) -> list[HinCollection]:
    if cache_path and cache_path.exists():
        raw = json.loads(cache_path.read_text(encoding="utf-8"))
        return [HinCollection(**item) for item in raw]

    session = cloudscraper.create_scraper()
    html = session.get(HIN_INDEX, timeout=60).text
    collections = build_catalog_from_index(html)

    if cache_path:
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        cache_path.write_text(
            json.dumps([asdict(c) for c in collections], indent=2),
            encoding="utf-8",
        )
    return collections
