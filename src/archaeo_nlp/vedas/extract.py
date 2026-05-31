"""Extract readable verse text from sacred-texts.com HTML pages."""

from __future__ import annotations

import re
from urllib.parse import urlparse

from bs4 import BeautifulSoup, NavigableString, Tag

SKIP_LINE = re.compile(
    r"^(?:"
    r"sacred texts|hinduism|index\||faq|contact|search|buy (?:this )?book|"
    r"support the archive|internet sacred text archive|"
    r"copyright|terms of service|sacred-texts\.com|"
    r"previous\s*:|next\s*:|start reading|page index|contents"
    r")",
    re.I,
)

ATTRIBUTION = re.compile(
    r",?\s*tr\.?\s*by\b|at sacred-texts\.com|\[\d{4}\]",
    re.I,
)

HEADER_ONLY = re.compile(
    r"^(?:Rig Veda|Sama Veda|Yajur Veda|Atharva Veda|White Yajur|"
    r"Ralph T\.?H\.? Griffith|Arthur Berriedale Keith|Maurice Bloomfield|"
    r"F\. Max Müller|Hermann Oldenberg|A\.A\. Macdonell)$",
    re.I,
)

VERSE_LINE = re.compile(r"^\d+\s+\S")


def _is_boilerplate(line: str) -> bool:
    line = line.strip()
    if not line or len(line) < 4:
        return True
    if SKIP_LINE.match(line):
        return True
    if line.count("|") >= 2 and "sacred" in line.lower():
        return True
    if HEADER_ONLY.match(line):
        return True
    return False


def _clean_line(line: str) -> str:
    line = re.sub(r"\s+", " ", line).strip()
    line = ATTRIBUTION.sub("", line).strip(" ,.")
    return line


def _title_from_soup(soup: BeautifulSoup) -> str | None:
    for tag in soup.find_all(["h1", "h2", "h3", "h4"]):
        text = tag.get_text(" ", strip=True)
        if text and not _is_boilerplate(text) and len(text) < 200:
            if "sacred text archive" not in text.lower():
                return text
    if soup.title:
        t = soup.title.get_text(strip=True)
        t = re.sub(r"\s*\|.*$", "", t).strip()
        if t:
            return t
    return None


def _lines_from_element(el: Tag) -> list[str]:
    text = el.get_text("\n", strip=True)
    return [_clean_line(ln) for ln in text.splitlines()]


def extract_page_text(html: str, url: str) -> dict:
    """Return title, body text, and verse lines from a sacred-texts page."""
    soup = BeautifulSoup(html, "lxml")
    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()

    title = _title_from_soup(soup)
    lines: list[str] = []

    body = soup.find("body")
    if not body:
        return {"title": title, "text": "", "lines": [], "url": url}

    for el in body.find_all(["p", "blockquote", "pre", "li"]):
        if isinstance(el, NavigableString):
            continue
        for ln in _lines_from_element(el):
            if _is_boilerplate(ln):
                continue
            if ATTRIBUTION.search(ln) and len(ln) < 120:
                continue
            lines.append(ln)

    if not lines:
        # Sanskrit / older layouts often put text in tables or bare body nodes.
        for ln in _lines_from_element(body):
            if _is_boilerplate(ln):
                continue
            if ln.lower() in {"index", "english", "next", "previous", "sacred texts", "hinduism"}:
                continue
            if ATTRIBUTION.search(ln) and len(ln) < 120:
                continue
            lines.append(ln)

    # De-duplicate consecutive identical lines (nav repeats)
    deduped: list[str] = []
    for ln in lines:
        if deduped and deduped[-1] == ln:
            continue
        deduped.append(ln)

    # Prefer numbered verse lines when present (typical hymn layout)
    verses = [ln for ln in deduped if VERSE_LINE.match(ln)]
    body_lines = verses if verses else deduped

    text = "\n".join(body_lines).strip()
    return {
        "title": title,
        "text": text,
        "lines": body_lines,
        "url": url,
    }


def parse_location(url: str, corpus_id: str) -> dict:
    """Infer book/chapter/hymn identifiers from URL where possible."""
    path = urlparse(url).path
    name = path.rsplit("/", 1)[-1].replace(".htm", "")
    loc: dict[str, int | str | None] = {
        "book": None,
        "hymn": None,
        "section": name,
    }

    m = re.search(r"rv(\d{2})(\d{3})", name)
    if m:
        loc["book"], loc["hymn"] = int(m.group(1)), int(m.group(2))
        return loc

    m = re.search(r"av(\d{2})(\d{3})", name)
    if m:
        loc["book"], loc["hymn"] = int(m.group(1)), int(m.group(2))
        return loc

    m = re.search(r"avbook(\d{2})", name)
    if m:
        loc["book"] = int(m.group(1))
        return loc

    m = re.search(r"yv(\d+)", name)
    if m:
        loc["book"] = int(m.group(1))
        return loc

    if corpus_id == "samaveda_griffith":
        loc["section"] = "full_text"
    return loc


def make_record_id(corpus_id: str, url: str, loc: dict) -> str:
    if loc.get("book") is not None and loc.get("hymn") is not None:
        return f"{corpus_id}:{loc['book']}:{loc['hymn']}"
    if loc.get("book") is not None:
        return f"{corpus_id}:{loc['book']}"
    section = loc.get("section") or "page"
    return f"{corpus_id}:{section}"
