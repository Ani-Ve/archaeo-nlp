# Archaeo NLP

Single Python (FastAPI) application: an NLP toolkit for archaeological texts and a browser for a pre-scraped Hindu corpus. No database — all data is file-based under `data/` (committed to the repo, ~400MB).

## Cursor Cloud specific instructions

- Python deps live in a repo-local virtualenv at `.venv/` (gitignored). The startup update script creates it and installs `requirements.txt` plus `pytest`. Use `.venv/bin/python` / `.venv/bin/pytest` to avoid the system Python.
- `pytest` is required for the test suite but is intentionally not in `requirements.txt`; the update script installs it separately.
- Standard commands (see `README.md`):
  - Tests: `.venv/bin/python -m pytest tests/`
  - CLI smoke test: `.venv/bin/python main.py --demo`
  - Web dev server: `DEV=1 .venv/bin/python run_web.py` → http://127.0.0.1:8000 (pages: `/`, `/archaeo`, `/vedas`). `DEV=1` enables uvicorn hot reload.
- No linter is configured in this repo (no flake8/ruff/black config); "lint" effectively means running the pytest suite.
- The scraper scripts under `scripts/` hit sacred-texts.com and may be blocked from cloud IPs (see `DEPLOY.md`); they are not needed to run or test the app since `data/` is already committed.
- spaCy + `en_core_web_sm` is optional (improves place-name recall). The app runs fine without it in gazetteer-only mode; do not add it to the update script.
