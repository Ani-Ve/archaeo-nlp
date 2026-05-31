from __future__ import annotations

import json
import sys
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from archaeo_nlp.pipeline import ArchaeoPipeline
from archaeo_nlp.text_analytics import TextAnalytics
from archaeo_nlp.hin.store import HinCorpusStore

app = FastAPI(title="Archaeo NLP", version="0.3.0")
pipeline = ArchaeoPipeline(ROOT)
text_analytics = TextAnalytics(
    ROOT / "data" / "lexicon" / "vedic_terms.json",
    ROOT / "data" / "places" / "gazetteer.json",
)
corpus_store = HinCorpusStore(ROOT / "data" / "hin", ROOT / "data" / "vedas")
STATIC_DIR = Path(__file__).resolve().parent / "static"


class AnalyzeRequest(BaseModel):
    text: str = Field(min_length=1, max_length=20000)


class TextAnalyzeRequest(BaseModel):
    text: str = Field(min_length=1, max_length=100000)


@app.get("/")
def home() -> FileResponse:
    return FileResponse(STATIC_DIR / "home.html")


@app.get("/archaeo")
def archaeo_page() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/vedas")
def vedas_page() -> FileResponse:
    return FileResponse(STATIC_DIR / "vedas.html")


@app.get("/api/hin/interactive-corpus")
def download_interactive_corpus() -> FileResponse:
    path = ROOT / "data" / "hin" / "interactive_corpus.txt"
    if not path.exists():
        raise HTTPException(
            status_code=404,
            detail="Run: python scripts/build_interactive_corpus.py --rebuild",
        )
    return FileResponse(path, filename="interactive_corpus.txt", media_type="text/plain")


@app.get("/api/hin/places-glossary")
def download_places_glossary() -> FileResponse:
    path = ROOT / "data" / "hin" / "interactive_places_glossary.txt"
    if not path.exists():
        raise HTTPException(status_code=404, detail="Glossary not built yet.")
    return FileResponse(
        path, filename="interactive_places_glossary.txt", media_type="text/plain"
    )


@app.get("/api/samples")
def list_samples() -> list[dict]:
    samples_path = ROOT / "data" / "samples" / "sample_texts.json"
    with samples_path.open(encoding="utf-8") as handle:
        return json.load(handle)


@app.post("/api/analyze")
def analyze(request: AnalyzeRequest) -> dict:
    text = request.text.strip()
    if not text:
        raise HTTPException(status_code=400, detail="Text cannot be empty.")
    return pipeline.analyze(text).to_dict()


@app.post("/api/text/analyze")
def analyze_text(request: TextAnalyzeRequest) -> dict:
    text = request.text.strip()
    if not text:
        raise HTTPException(status_code=400, detail="Text cannot be empty.")
    result = text_analytics.analyze(text)
    from archaeo_nlp.place_extractor import PlaceExtractor

    pe = PlaceExtractor()
    place_entities = []
    for m in pe.extract_all(text):
        if m.resolved:
            place_entities.append(m.resolved.to_entity())
        else:
            from archaeo_nlp.entities import Entity

            place_entities.append(
                Entity(
                    text=m.matched_text,
                    label="PLACE",
                    start=m.start,
                    end=m.end,
                    metadata={"source": m.source, "mapped": "false"},
                )
            )
    return {
        **result.to_dict(),
        "text": text,
        "locations": [m.to_dict() for m in pe.extract_all(text)],
        "entities": result.vedic_matches
        + [
            {
                "text": e.text,
                "label": e.label,
                "start": e.start,
                "end": e.end,
                "metadata": e.metadata,
            }
            for e in place_entities
        ],
    }


def _corpus_meta(corpus_id: str) -> dict:
    corpora = {c["id"]: c for c in corpus_store.list_corpora()}
    if corpus_id not in corpora:
        raise HTTPException(status_code=404, detail="Corpus not found.")
    meta = corpora[corpus_id]
    records = corpus_store.load_corpus(corpus_id)
    books = sorted({r["book"] for r in records if r.get("book") is not None})
    return {**meta, "record_count": len(records), "books": books}


@app.get("/api/hin/corpora")
@app.get("/api/vedas/corpora")
def list_corpus() -> list[dict]:
    return corpus_store.list_corpora()


@app.get("/api/hin/corpus/{corpus_id}")
@app.get("/api/vedas/corpus/{corpus_id}")
def get_corpus_meta(corpus_id: str) -> dict:
    return _corpus_meta(corpus_id)


@app.get("/api/hin/corpus/{corpus_id}/records")
@app.get("/api/vedas/corpus/{corpus_id}/records")
def search_corpus_records(
    corpus_id: str,
    q: str = Query(default=""),
    book: int | None = None,
    limit: int = Query(default=40, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> dict:
    _corpus_meta(corpus_id)
    summaries, total = corpus_store.search(
        corpus_id, query=q, book=book, limit=limit, offset=offset
    )
    return {
        "records": [
            {
                "id": s.id,
                "title": s.title,
                "book": s.book,
                "hymn": s.hymn,
                "char_count": s.char_count,
                "preview": s.preview,
            }
            for s in summaries
        ],
        "total": total,
        "limit": limit,
        "offset": offset,
    }


@app.get("/api/hin/record/{record_id:path}")
@app.get("/api/vedas/record/{record_id:path}")
def get_corpus_record(record_id: str) -> dict:
    record = corpus_store.get_record(record_id)
    if not record:
        raise HTTPException(status_code=404, detail="Record not found.")
    return record


app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
