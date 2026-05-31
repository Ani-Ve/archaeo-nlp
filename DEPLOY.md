# Deploy Archaeo NLP

The app is a **FastAPI + uvicorn** server (`web/server.py`). It needs the **`data/`** folder (corpus + gazetteers). That folder is **~400MB** and is **gitignored** by default (`data/hin/`, `data/vedas/`), so a plain `git push` deploy will **not** include your scraped texts unless you change that.

## Fastest: Docker on your machine (smoke test)

```bash
cd archaeo-nlp
docker build -t archaeo-nlp .
docker run --rm -p 8000:8000 archaeo-nlp
```

Open http://127.0.0.1:8000/vedas

## Deploy to Render (recommended, free tier)

1. Commit deployment files; **include corpus data** (pick one):
   - **Option A:** Temporarily allow data in git (large repo), or use [Git LFS](https://git-lfs.com/) for `data/hin/` and `data/vedas/`.
   - **Option B:** Build Docker image locally and push to Docker Hub / GHCR, then point Render at the image.
2. Push to GitHub.
3. [Render](https://render.com) → **New → Blueprint** (or Web Service) → connect repo.
4. Render reads `render.yaml` and builds the `Dockerfile`.
5. Set **Instance type** with ≥512MB RAM (sklearn loads at startup).

Public URL will look like: `https://archaeo-nlp.onrender.com`

## Deploy to Railway / Fly.io

**Railway:** New project → Deploy from GitHub → uses `Dockerfile` automatically.

**Fly.io:**

```bash
fly launch --no-deploy
fly volumes create archaeo_data --size 1   # if data not in image
fly deploy
```

Set `internal_port = 8000` in `fly.toml` and env `PORT=8000`.

## VPS (DigitalOcean, Linode, EC2)

```bash
git clone <your-repo> && cd archaeo-nlp
# rsync data/ from your laptop if not in git:
# rsync -avz ./data/ user@server:~/archaeo-nlp/data/

python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
export PYTHONPATH=$PWD/src
export PORT=8000
uvicorn web.server:app --host 0.0.0.0 --port $PORT
```

Use **nginx + systemd** or **Caddy** for HTTPS in front of uvicorn.

## Environment variables

| Variable | Default | Purpose |
|----------|---------|---------|
| `PORT` | `8000` | Listen port (Render/Railway set this) |
| `HOST` | `0.0.0.0` | Bind address in Docker |

## What not to run on the server

- **Scrapers** (`scrape_hindu_corpus.py`) — run locally; sacred-texts may block cloud IPs.
- **Reload mode** — use production uvicorn without `--reload`.

## Pre-deploy checklist

- [ ] `data/hin/raw/` or `data/hin/corpora/` present (Vedas UI needs corpus)
- [ ] `data/places/*.json` committed (small)
- [ ] Optional: `python scripts/build_interactive_corpus.py --rebuild` for download endpoints
- [ ] Do **not** commit `.venv` or secrets

## Local vs public

| | Local | Deployed |
|--|-------|----------|
| URL | http://127.0.0.1:8000 | https://your-service.onrender.com |
| Start | `python run_web.py` | Docker / Render |
| Data | Already on disk | Must ship `data/` in image or volume |
