import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from archaeo_nlp.text_analytics import TextAnalytics


def test_text_analytics_finds_terms_and_counts():
    analytics = TextAnalytics(ROOT / "data" / "lexicon" / "vedic_terms.json")
    result = analytics.analyze("Agni, the God, brings wealth and glory to the priest.")
    assert result.word_count >= 8
    assert result.top_terms
    assert any(m["text"].lower() == "agni" for m in result.vedic_matches)
    assert "locations" in result.to_dict()
