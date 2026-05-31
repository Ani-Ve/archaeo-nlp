import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from archaeo_nlp.pipeline import ArchaeoPipeline


def test_pipeline_extracts_entities_and_dates():
    pipeline = ArchaeoPipeline(ROOT)
    text = (
        "Excavation at Sector B uncovered Neolithic pottery sherds dated to "
        "6200 cal BP within a sealed context."
    )
    result = pipeline.analyze(text)

    labels = {entity.label for entity in result.entities}
    assert "PERIODS" in labels
    assert "ARTIFACTS" in labels
    assert result.document_type.label == "excavation_report"
    assert any(date.kind == "radiocarbon" for date in result.dates)


def test_classifier_handles_survey_language():
    pipeline = ArchaeoPipeline(ROOT)
    text = "Pedestrian survey recorded surface scatters along the terrace transect."
    result = pipeline.analyze(text)
    assert result.document_type.label == "survey"
