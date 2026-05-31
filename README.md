# Archaeo NLP

Natural language processing for archaeological texts: document classification, entity extraction, date parsing, and domain term highlighting.

## Quick start

```bash
cd ~/Projects/archaeo-nlp
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python main.py --demo
```

Analyze your own text:

```bash
python main.py "Excavation at Unit 14 recovered Roman pottery dated to 180 CE."
python main.py --file report.txt --json
```

## Web UI

```bash
pip install -r requirements.txt
python run_web.py
```

Open [http://127.0.0.1:8000](http://127.0.0.1:8000) in your browser:

| Page | URL | Purpose |
|------|-----|---------|
| Home | `/` | Hub linking both tools |
| Archaeology | `/archaeo` | Classify reports, extract entities & dates |
| Vedas | `/vedas` | Browse scraped corpus, search hymns, run text NLP |

Run tests:

```bash
python -m pytest tests/
```

## What it does

| Component | Purpose |
|-----------|---------|
| **Document classifier** | Labels text as excavation report, survey, artifact analysis, bioarchaeology, or field notes |
| **Entity extractor** | Finds periods, artifacts, materials, site references, contexts, and methods |
| **Date parser** | Extracts radiocarbon (BP), BCE/CE, centuries, and ka dates |
| **Term extractor** | Surfaces repeated archaeology-specific vocabulary |
| **Place resolver** | Maps ancient/site names to modern equivalents with archaeology notes |

## Project layout

```
archaeo-nlp/
├── data/lexicon/          # Domain dictionaries (periods, artifacts, materials)
├── data/samples/          # Training/demo archaeological texts
├── src/archaeo_nlp/       # Pipeline modules
├── tests/
└── main.py
```

Extend the lexicon by editing JSON files in `data/lexicon/`.

## Hindu corpus (sacred-texts.com)

Scrape the full [Hinduism index](https://www.sacred-texts.com/hin/index.htm) (Vedas, Upanishads, Puranas, epics, law books, Vedanta, later texts):

```bash
pip install -r requirements.txt
python scripts/scrape_hindu_corpus.py --refresh-catalog --list
python scripts/scrape_hindu_corpus.py --discover-only
python scripts/scrape_hindu_corpus.py --skip rigveda
python scripts/scrape_hindu_corpus.py
```

Legacy Veda-only scraper: `python scripts/scrape_vedas.py`

Output layout:

```
data/hin/
├── catalog.json
├── hin_corpus.jsonl
├── corpora/<id>/
├── raw/<id>/
└── checkpoints/
```

Rig Veda under `data/vedas/` is auto-imported on first run.

### Interactive text file (places + archaeology)

Build one file with every scraped passage, ancient→modern place names, and archaeology notes:

```bash
python scripts/build_interactive_corpus.py --rebuild   # full file
python scripts/build_interactive_corpus.py --append    # add only new scrapes
```

Output:

- `data/hin/interactive_corpus.txt` — main file to search and read
- `data/hin/interactive_places_glossary.txt` — master place index

Open in Terminal: `open ~/Projects/archaeo-nlp/data/hin/interactive_corpus.txt`

### All place names in the books

The system does **not** use a trained ML model for places. By default it runs **archaeology-only** mode: rivers, cities, excavated regions—not tribal names (Bharata, Kuru) or epic characters (Gandhari, Krishna the deity). Config: `data/places/archaeology_scope.json` and `data/lexicon/epic_and_vedic_persons.json`.

```bash
# Every archaeological place form in the corpus (default)
python scripts/extract_all_places.py
# Include tribal/literary homonyms (old behavior)
python scripts/extract_all_places.py --include-tribal-and-literary
# → data/hin/all_places_index.json
# → data/hin/all_places_index.txt   (human-readable)

# Frequent names not yet in the gazetteer (candidates to add)
python scripts/mine_place_candidates.py
# → data/places/candidates_to_map.json

# Rebuild interactive file with all detected places per passage
python scripts/build_interactive_corpus.py --rebuild
```

Add a place: edit `data/places/indic_geography.json` (or `gazetteer.json`), then re-run the scripts above.

### Research use (accuracy / validation)

Place detection is **gazetteer matching**, not validated NER. For papers:

```bash
PYTHONPATH=src python3 scripts/extract_all_places.py
PYTHONPATH=src python3 scripts/places_research_report.py --preset conservative   # rivers & well-attested sites
PYTHONPATH=src python3 scripts/places_research_report.py --preset literary_geography
```

Outputs under `data/hin/research/`: confidence-filtered stats, `audit_sample_*.jsonl` for manual precision checks, and `validation_checklist.md`.

Each JSONL record includes `id`, `corpus_name`, `translator`, `book`, `hymn`, `title`, `text`, and `source_url`.
