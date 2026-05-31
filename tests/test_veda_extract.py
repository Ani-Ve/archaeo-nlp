"""Tests for Veda text extraction (no network)."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from archaeo_nlp.vedas.extract import extract_page_text, make_record_id, parse_location

SAMPLE_HTML = """
<html><head><title>Rig Veda 1.1 | Internet Sacred Text Archive</title></head>
<body>
<h3>HYMN I. Agni.</h3>
<p>Rig Veda, tr. by Ralph T.H. Griffith, [1896], at sacred-texts.com</p>
<p>1 I Laud Agni, the chosen Priest, God, minister of sacrifice.</p>
<p>2 Worthy is Agni to be praised by living as by ancient seers.</p>
<p>Sacred Texts | Hinduism</p>
</body></html>
"""


def test_extract_page_text():
    out = extract_page_text(SAMPLE_HTML, "https://www.sacred-texts.com/hin/rigveda/rv01001.htm")
    assert out["title"] == "HYMN I. Agni."
    assert "Laud Agni" in out["text"]
    assert "sacred-texts.com" not in out["text"].lower()
    assert len(out["lines"]) >= 2


def test_parse_location_rig():
    loc = parse_location(
        "https://www.sacred-texts.com/hin/rigveda/rv01001.htm",
        "rigveda_griffith",
    )
    assert loc["book"] == 1
    assert loc["hymn"] == 1
    assert make_record_id("rigveda_griffith", "", loc) == "rigveda_griffith:1:1"
