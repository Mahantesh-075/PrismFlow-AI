# PrismFlow AI

A multi-provider studio for drafting, refining and exporting images. The repository includes the original [PRD](PRD.md), [project flow](PROJECT_FLOW.md), FastAPI service, Celery worker, Redis configuration, Next.js studio, encrypted key vault, gallery and tests.

![Offline studio preview](docs/studio.png)

## Start locally

No credentials are needed for the default preview. Extract the archive and open a terminal inside prismflow-ai. With Docker Desktop running, use PowerShell.

```powershell
Copy-Item .env.example .env
docker compose up --build
```

On macOS or Linux use `cp .env.example .env` for the first command. Do this once, before configuring any credentials. Open [Studio](http://localhost:3000/studio), [Vault](http://localhost:3000/vault), [Gallery](http://localhost:3000/gallery) or [API docs](http://localhost:8000/docs). Use localhost consistently for CORS and device identity. Run `docker compose down` to stop. Removing the assets volume also removes local keys, gallery and files.

Try Generate image, then repeat the same settings to see a cached response. Upgrade to Master reuses the raw prompt, variables and seed. Providers may interpret or ignore seeds differently. Generated files appear in the gallery. The offline renderer produces a seeded mountain illustration to exercise the full workflow. It cannot depict arbitrary instructions or typeset the supplied text.

## Without Docker

Use Python 3.11+ and Node 24 with npm. Tested with Python 3.12. Use two PowerShell terminals starting at repository root. Leave REDIS_URL empty and USE_WORKER=false for a single-process development session.

```powershell
cd backend
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

```powershell
cd frontend
npm ci
npm run dev
```

On POSIX systems run `python3.12 -m venv .venv`, then `source .venv/bin/activate` in backend and use python for the install and uvicorn commands. requirements.lock records the tested Python 3.12 Linux dependency versions. The frontend defaults to http://localhost:8000. For another origin set NEXT_PUBLIC_API_URL before building the frontend and set ORIGIN to the exact browser origin on the backend. Never expose provider keys to Next.js.

## Studio behaviour

| Control | Result |
|---|---|
| Draft | Tier 1 Cloudflare or Hugging Face |
| Standard | Tier 2 Hugging Face, Together or optional NVIDIA NIM |
| Master | Tier 3 Google or Together |
| Auto | Compiler chooses a tier. Draft remains the initial selection |
| Smart Enhance | Groq first, then Gemini Flash with server credentials. Deterministic local expansion otherwise |
| Templates | 1280 × 720 thumbnail, 3000 × 3000 album cover, 1024-square raster logo or freeform |
| 4x Upscale | Local Lanczos or a configured super-resolution service. Requests exceeding 20 MP are rejected, including 4× of an album cover |
| Remove BG | Local corner-colour approximation for flat backgrounds or configured segmentation service |
| Export | WebP, PNG, or JPEG with transparent pixels composited on white |

Template dimensions are final output sizes. They do not imply native model resolution. The normalizer uses a centred crop. Postprocessing creates a new gallery item without spending an image generation credit.

## Enable providers deliberately

1. Read [Operations and security](docs/OPERATIONS.md). Before sharing the app, configure Supabase, secure Redis and a separate master key.
2. Set OFFLINE=false and restart. Enter a personal provider token at /vault or supply the relevant server pool keys in the root .env. Cloudflare requires CLOUDFLARE_ACCOUNT_ID for both paths. If no image credentials exist, the mock still runs. Pick a supported tier when only one provider is available.
3. Check the returned provider, model and source. Accounts need access to the configured models. Some APIs require paid billing. Pool use can cost the server operator. The UI never retrieves saved key material.
4. For queued rendering set USE_WORKER=true with Redis and a running worker. Compose includes the worker. For native Linux development run `celery -A app.worker:celery worker --concurrency=2 -l warning` in the same backend environment. The HTTP client waits for the job and polls routing status.

## Verify and publish the source

With the virtual environment active, run in backend.

```bash
python -m pip check
ruff check --isolated app tests
mypy app
pytest -q
```

In frontend run `npm ci`, `npm run lint`, `npm run typecheck`, `npm run build` and `npm start`. The included checks workflow also exercises Compose on a Docker-capable runner.

Create an empty GitHub repository and replace YOUR_USERNAME below. Review the staged paths before committing.

```bash
git init -b main
git add .github .env.example .gitignore README.md PRD.md PROJECT_FLOW.md docker-compose.yml docs backend frontend
git status --short
git commit -m "Initialize PrismFlow AI studio and encrypted provider router"
git remote add origin https://github.com/YOUR_USERNAME/prismflow-ai.git
git push -u origin main
```
