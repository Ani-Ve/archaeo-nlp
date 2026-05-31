"""Veda text collections on sacred-texts.com (Hinduism index, #vedas section)."""

from __future__ import annotations

from dataclasses import dataclass
import re


@dataclass(frozen=True)
class VedaCorpus:
    id: str
    name: str
    translator: str
    year: int | None
    index_url: str
    """Regex; only matching /hin/... paths under this corpus are fetched."""
    page_pattern: re.Pattern[str]
    """Seed paths used when the index alone does not list every page."""
    seed_paths: tuple[str, ...] = ()


BASE = "https://www.sacred-texts.com"

# English translations listed under "The Vedas" at /hin/index.htm#vedas
VEDA_CORPORA: tuple[VedaCorpus, ...] = (
    VedaCorpus(
        id="rigveda_griffith",
        name="Rig Veda",
        translator="Ralph T.H. Griffith",
        year=1896,
        index_url=f"{BASE}/hin/rigveda/index.htm",
        page_pattern=re.compile(r"/hin/rigveda/rv\d{5}\.htm$"),
        seed_paths=tuple(f"/hin/rigveda/rvi{i:02d}.htm" for i in range(1, 11)),
    ),
    VedaCorpus(
        id="samaveda_griffith",
        name="Sama Veda",
        translator="Ralph T.H. Griffith",
        year=1895,
        index_url=f"{BASE}/hin/sv.htm",
        page_pattern=re.compile(r"/hin/sv\.htm$"),
    ),
    VedaCorpus(
        id="yajur_black_keith",
        name="Yajur Veda (Taittiriya Sanhita)",
        translator="Arthur Berriedale Keith",
        year=1914,
        index_url=f"{BASE}/hin/yv/index.htm",
        page_pattern=re.compile(r"/hin/yv/yv\d+\.htm$"),
    ),
    VedaCorpus(
        id="yajur_white_griffith",
        name="White Yajur Veda",
        translator="Ralph T.H. Griffith",
        year=1899,
        index_url=f"{BASE}/hin/wyv/index.htm",
        page_pattern=re.compile(r"/hin/wyv/wyv[a-z0-9]+\.htm$"),
        seed_paths=("/hin/wyv/wyvtoc.htm", "/hin/wyv/wyvpref.htm"),
    ),
    VedaCorpus(
        id="atharvaveda_griffith",
        name="Atharva Veda (Griffith)",
        translator="Ralph T.H. Griffith",
        year=1896,
        index_url=f"{BASE}/hin/av/index.htm",
        page_pattern=re.compile(r"/hin/av/av\d{5}\.htm$"),
        seed_paths=tuple(f"/hin/av/avbook{i:02d}.htm" for i in range(1, 21)),
    ),
    VedaCorpus(
        id="atharvaveda_bloomfield",
        name="Atharva Veda (Bloomfield, SBE 42)",
        translator="Maurice Bloomfield",
        year=1897,
        index_url=f"{BASE}/hin/sbe42/index.htm",
        page_pattern=re.compile(r"/hin/sbe42/av\d{3}\.htm$"),
    ),
    VedaCorpus(
        id="vedic_hymns_sbe32",
        name="Vedic Hymns, Part I (SBE 32)",
        translator="F. Max Müller et al.",
        year=1891,
        index_url=f"{BASE}/hin/sbe32/index.htm",
        page_pattern=re.compile(r"/hin/sbe32/[a-z0-9]+\.htm$"),
    ),
    VedaCorpus(
        id="vedic_hymns_sbe46",
        name="Vedic Hymns, Part II (SBE 46)",
        translator="Hermann Oldenberg",
        year=1897,
        index_url=f"{BASE}/hin/sbe46/index.htm",
        page_pattern=re.compile(r"/hin/sbe46/[a-z0-9]+\.htm$"),
    ),
    VedaCorpus(
        id="vedic_reader_macdonell",
        name="A Vedic Reader for Students",
        translator="A.A. Macdonell",
        year=1917,
        index_url=f"{BASE}/hin/vedaread.htm",
        page_pattern=re.compile(r"/hin/vedaread[a-z0-9]*\.htm$"),
        seed_paths=("/hin/vedaread.htm",),
    ),
)


CORPUS_BY_ID = {c.id: c for c in VEDA_CORPORA}
