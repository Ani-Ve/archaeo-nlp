# Place extraction — research validation checklist

Use this when citing the archaeo-nlp corpus in a paper or thesis.

## 1. Methods paragraph (copy and adapt)

> Place names were detected by case-insensitive word-boundary matching against a
> curated gazetteer (`data/places/*.json`, N≈166 entries). Matches were aggregated
> by surface form and filtered by mapping confidence tier. This is dictionary recall,
> not supervised NER; precision was estimated on a manual audit sample.

Report: gazetteer version (git commit hash), scripts run, translator corpora included.

## 2. Choose a confidence preset

| Preset | Use when |
|--------|----------|
| `conservative` | Only well-identified rivers/cities (`high`) |
| `rivers_and_cities` | Rigvedic geography + disputed river IDs |
| `literary_geography` | DH / religious studies — what texts *say* |
| `epic_narrative` | Mahabharata/Ramayana place-talk (tribes + cities) |
| `all_except_mythic` | Full gazetteer minus Meru/Jambudvipa-style entries |

```bash
PYTHONPATH=src python3 scripts/places_research_report.py --preset conservative
```

## 3. Manual audit (required before strong claims)

1. Open `data/hin/research/audit_sample_<preset>.jsonl`.
2. For each row, label: **place** / **person-or-tribe** / **other** / **unclear**.
3. Precision ≈ place / (place + person + other). Target ≥90% for `conservative`, ≥70% for `literary_geography`.
4. Record N, preset, date in supplementary materials.

## 4. Discipline-specific checks

### Vedic geography
- Separate **river names** (Sindhu, Sarasvati) from **tribal names** (Bharata, Puru).
- Flag `disputed_identification` — never cite modern map without Witzel/parpola-style sources.
- Note translation (Griffith vs. Keith) in corpus metadata.

### Epic narrative (Mahabharata / Ramayana)
- Treat Kuru, Virata, Bharata as **polities in the text**, not excavated borders.
- Cross-check counts against a hand-read chapter sample.

### Buddhist / historic sites
- Prefer `conservative` preset (Nalanda, Sarnath, Rajgir).
- Archaeology blurbs are pointers — cite ASI reports or published monographs.

## 5. What you can claim

| Claim | OK? |
|-------|-----|
| "The gazetteer term X appears N times in corpus Y" | Yes, if audit precision acceptable |
| "Passages co-mention rivers A and B" | Yes, with passage_ids cited |
| "X is archaeologically proven to be Y" | **No** — use primary archaeology literature |
| "Complete list of all places in the Vedas" | **No** — gazetteer is incomplete |

## 6. Reproduce

```bash
PYTHONPATH=src python3 scripts/extract_all_places.py
PYTHONPATH=src python3 scripts/places_research_report.py --preset literary_geography --sample-size 50
```
