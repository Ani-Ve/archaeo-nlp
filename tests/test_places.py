import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from archaeo_nlp.pipeline import ArchaeoPipeline
from archaeo_nlp.places import PlacesGazetteer


def test_resolves_vedic_place_to_modern_name():
    gazetteer = PlacesGazetteer(
        ROOT / "data" / "places" / "gazetteer.json",
        archaeology_only=False,
    )
    text = "They praised Agni beside the Sarasvati and the Yamuna."
    locations = gazetteer.resolve(text)
    ids = {loc.place_id for loc in locations}
    assert "sarasvati" in ids
    assert "yamuna" in ids
    sarasvati = next(loc for loc in locations if loc.place_id == "sarasvati")
    assert "Ghaggar" in sarasvati.modern_name
    assert sarasvati.archaeology.get("notable_sites")


def test_pipeline_includes_locations_for_archaeology_site():
    pipeline = ArchaeoPipeline(ROOT)
    text = "Survey near Pompeii documented Roman pottery in sealed context."
    result = pipeline.analyze(text)
    assert any(loc.place_id == "pompeii" for loc in result.locations)
    assert any(e.label == "PLACE" for e in result.entities)
