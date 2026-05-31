"""Discover HTML content pages for a sacred-texts /hin/ collection."""

from __future__ import annotations

import re
import time
from collections import deque
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup

BASE = "https://www.sacred-texts.com"

HUB_FILENAME = re.compile(
    r"^(?:index|toc|contents|title|tp|pref|preface|errata|copyright|"
    r"pageidx|mahaprog|prog|readme|start|sanidx|unicode)\.htm$|"
    r"^(?:book|vol|part|mbsi|rvi|avbook|wyvtoc|wyvpref)\d*\.htm$|"
    r"^yv\d+\.htm$",
    re.I,
)

# Fetched to find more links but usually not saved as text
EXPAND_ONLY = re.compile(
    r"^(?:mbsi|rvi|avbook)\d+\.htm$",
    re.I,
)

# Section chains (Upanishads): save text and follow "next" links
SECTION_CHAIN = re.compile(r"^up\d+[a-z]\.htm$", re.I)

# Single-file corpora at /hin/foo.htm
SINGLE_FILE = re.compile(r"^/hin/[^/]+\.htm$")


def path_prefix_for(index_url: str) -> str:
    path = urlparse(index_url).path
    if SINGLE_FILE.match(path):
        return path
    if path.count("/") >= 3:
        return path.rsplit("/", 1)[0] + "/"
    return "/hin/"


def is_hub_url(url: str) -> bool:
    name = urlparse(url).path.split("/")[-1]
    return bool(HUB_FILENAME.match(name))


def should_expand(url: str) -> bool:
    name = urlparse(url).path.split("/")[-1]
    if is_hub_url(url):
        return True
    if EXPAND_ONLY.match(name) or SECTION_CHAIN.match(name):
        return True
    return False


def should_save_content(url: str) -> bool:
    name = urlparse(url).path.split("/")[-1]
    if is_hub_url(url) or EXPAND_ONLY.match(name):
        return False
    return True


def discover_html_pages(
    fetch,
    index_url: str,
    *,
    delay: float = 0.0,
    max_hub_pages: int = 400,
) -> list[str]:
    """Return content page URLs under the same collection prefix."""
    prefix = path_prefix_for(index_url)
    if prefix.endswith(".htm"):
        return [urljoin(BASE, prefix)]

    content: set[str] = set()
    visited_hubs: set[str] = set()
    queue: deque[str] = deque([index_url])

    while queue and len(visited_hubs) < max_hub_pages:
        url = queue.popleft()
        if url in visited_hubs:
            continue
        visited_hubs.add(url)

        try:
            html = fetch(url)
        except Exception:
            continue
        if delay:
            time.sleep(delay)

        if should_save_content(url):
            content.add(url)

        if not should_expand(url):
            continue

        soup = BeautifulSoup(html, "lxml")
        for anchor in soup.find_all("a", href=True):
            full = urljoin(url, anchor["href"])
            if not full.startswith(f"{BASE}/hin"):
                continue
            path = urlparse(full).path
            if not path.endswith(".htm"):
                continue
            if prefix.endswith(".htm"):
                if path != prefix:
                    continue
            elif not path.startswith(prefix):
                continue

            if should_expand(full):
                if full not in visited_hubs:
                    queue.append(full)
            elif should_save_content(full):
                content.add(full)

    return sorted(content)
