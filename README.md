# The Pitch Visualizer

Turn narrative text into a multi-panel visual storyboard (images + shareable HTML) via a FastAPI backend. One request runs:

1) **Segmentation** (break text into scenes)
2) **Prompt engineering** (turn each scene into an image-ready visual prompt)
3) **Image generation** (produce one image per scene using provider fallbacks)
4) **Persistence + rendering** (save `storyboard.json`, serve HTML + images)

This repository is designed to run end-to-end **even without API keys**, using layered fallbacks.

## Capabilities

- **FastAPI** service with a minimal HTML UI (Jinja templates)
- **Synchronous generation** (`POST /generate`) or **streaming generation** (`POST /generate/stream` + SSE)
- **Scene segmentation** with fallbacks: NLTK → spaCy → regex
- **Prompt engineering** with fallbacks: Gemini → Hugging Face (Mistral) → deterministic rules
- **Image generation** with fallbacks: Pollinations → Picsum → Hugging Face (SDXL) → Pillow placeholder
- **Style consistency**: a style suffix is appended to every engineered prompt
- **4 styles**: `cinematic`, `anime`, `watercolor`, `sketch`
- **Persisted outputs**: `outputs/storyboards/<storyboard_id>/storyboard.json` + panel images
- Docker + Render deployment configs included

## Tech Stack

- **API**: FastAPI, Uvicorn
- **Templating/UI**: Jinja2, vanilla JS (EventSource for SSE)
- **Config**: Pydantic Settings (`.env` supported)
- **NLP**: NLTK (punkt), spaCy (`en_core_web_sm` optional)
- **LLM prompt enhancement**: Google Generative AI (Gemini 1.5 Flash), Hugging Face Inference (Mistral)
- **Images**: Pollinations, Picsum, Hugging Face Inference (SDXL), Pillow
- **Tests**: pytest, pytest-asyncio, httpx, pytest-cov

## Project Structure (Roles)

- `app/main.py` — FastAPI app wiring, middleware, lifecycle logging
- `app/api/routes.py` — HTTP routes (UI, generation, streaming/SSE, health, file serving)
- `app/core/config.py` — environment-driven configuration (ports, limits, provider keys)
- `app/models/schemas.py` — Pydantic request/response models + style catalog
- `app/services/segmentation_service.py` — splits narrative into scenes (with fallbacks)
- `app/services/prompt_service.py` — prompt engineering (Gemini → HF → rules)
- `app/services/image_service.py` — image provider chain + async batch generation
- `app/services/storyboard_service.py` — pipeline orchestration + persistence
- `app/templates/index.html` — input UI + streaming UI rendering
- `app/templates/storyboard.html` — storyboard viewer (reads persisted `storyboard.json`)
- `outputs/storyboards/` — generated storyboards (gitignored)
- `tests/` — unit + integration + API tests

## Architecture & Logic

### High-level flow

```
Client (Browser/UI)
  ├─ GET /                       -> HTML UI
  ├─ POST /generate              -> synchronous: returns full storyboard JSON
  └─ POST /generate/stream        -> starts background job, returns ids/URLs
         └─ GET /stream/{id}      -> SSE stream of progress/panels

StoryboardService
  ├─ SegmentationService          -> list[Scene(original_text=...)]
  ├─ PromptService                -> engineered_prompt per scene (style suffix appended)
  ├─ ImageService                 -> image per prompt via provider fallback chain
  └─ Save outputs/storyboards/{id}/storyboard.json

Viewer
  ├─ GET /storyboard/{id}         -> renders HTML from storyboard.json
  └─ GET /image/{id}/{filename}   -> serves panel images
```

### Why the fallback design?

The pipeline treats every “external dependency” as optional:

- **Segmentation**: if spaCy model isn’t installed, or NLTK isn’t usable, regex still works.
- **Prompt enhancement**: if Gemini or Hugging Face is unavailable, rules still produce usable prompts.
- **Images**: if a provider fails (network, rate limits, token missing), the next provider is tried.

This keeps the user experience predictable: you always get a storyboard, even if some panels are placeholders.

### Streaming mode (SSE)

- `POST /generate/stream` queues a background task and immediately returns `storyboard_id`, `stream_url`, and `html_url`.
- `GET /stream/{storyboard_id}` emits JSON events as SSE `data:` lines.
- Events include:
  - `{ "type": "progress", "step": "segmenting" | "enhancing" | "generating" | "queued" }`
  - `{ "type": "panel", "scene": { ...Scene... } }`
  - `{ "type": "complete", "html_url": ..., "total": ..., "processing_time_ms": ... }`
  - `{ "type": "error", "message": "..." }`

## API (Summary)

- `GET /` — HTML UI
- `POST /generate` — synchronous storyboard generation (returns `StoryboardResponse`)
- `POST /generate/stream` — starts streaming generation (returns ids/URLs)
- `GET /stream/{storyboard_id}` — SSE events
- `GET /storyboard/{storyboard_id}` — HTML viewer (loads persisted `storyboard.json`)
- `GET /image/{storyboard_id}/{filename}` — serves panel image files (validated)
- `GET /health` — status + which providers are configured/available

## Setup (Local Development)

### Prerequisites

- Python 3.11+
- (Optional) Docker / Docker Compose

### 1) Create a virtual environment and install dependencies

```bash
python -m venv .venv

# Windows PowerShell
.venv\Scripts\Activate.ps1

# macOS/Linux
source .venv/bin/activate

python -m pip install -r requirements.txt
```

### 2) Configure environment variables (API key management)

1. Copy the template:

```bash
# Windows (cmd)
copy .env.example .env

# macOS/Linux
cp .env.example .env
```

2. Add keys **only if you want higher-quality prompts and/or HF fallbacks**:

- `GEMINI_API_KEY` (optional)
- `HF_TOKEN` (optional)

Security notes:

- `.env` is intentionally gitignored (see `.gitignore`). Do not commit secrets.
- Prefer setting secrets via your shell/CI/hosting provider instead of storing them in files.
- If you accidentally shared a key, rotate it immediately.

### 3) (Optional) Install the spaCy model

spaCy improves sentence boundary detection, but it’s optional because the service falls back to regex.

```bash
python -m spacy download en_core_web_sm
```

### 4) Run the server

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8001 --reload
```

Open:

- http://localhost:8001

## Run with Docker

### Docker

```bash
docker build -t pitch-visualizer .
docker run -p 8001:8001 --env-file .env pitch-visualizer
```

### Docker Compose

```bash
docker compose up --build
```

## Deploy on Render

- Use `render.yaml` (Docker runtime).
- Set `GEMINI_API_KEY` / `HF_TOKEN` in the Render dashboard (do not hardcode them).
- The Render disk mounts to `/app/outputs` so generated storyboards persist.

## Prompt Engineering Methodology (Design Choices)

Prompt engineering is treated as a first-class step (not just “send the sentence to an image model”). Each sentence becomes a **visual instruction**:

- **Grounding**: setting + time of day + weather/environment
- **Cinematography**: camera angle, shot type, composition
- **Aesthetics**: lighting, mood, palette, texture
- **Safety/clean output**: no text/logos, no meta phrasing
- **Length control**: ≤ 80 words to keep prompts actionable

Implementation details:

- Gemini uses a strict system instruction (`GEMINI_SYSTEM_PROMPT`) that forces concise, purely-visual output.
- If Gemini is unavailable, an instruction template is used for HF Mistral.
- If both are unavailable, rules still enrich the text with lighting + atmosphere + composition.
- **Style suffix** is appended to every prompt regardless of backend, ensuring consistent art direction across panels.

## Configuration

All configuration comes from environment variables (Pydantic Settings loads `.env` automatically).

Common variables:

- `APP_HOST`, `APP_PORT`, `LOG_LEVEL`
- `OUTPUT_DIR` (default: `outputs/storyboards`)
- `MAX_TEXT_LENGTH` (default: 2000)
- `MAX_SCENES` (default: 8)
- `REQUEST_TIMEOUT` (seconds)

Provider variables:

- `GEMINI_API_KEY` — enables Gemini prompt enhancement
- `HF_TOKEN` — enables HF prompt enhancement (Mistral) and HF image fallback (SDXL)

## Tests

```bash
pytest -v

# or by suite
pytest tests/unit -v
pytest tests/integration -v
pytest tests/api -v

# coverage
pytest --cov=app tests/
```

## Troubleshooting

- spaCy model error: run `python -m spacy download en_core_web_sm` (optional).
- Slow/failed image generation: Pollinations/Picsum are network-dependent; the service will fall back to placeholders when needed.
- 422 validation errors: request `text` must be 20–2000 chars, `style` must be one of the supported values.

## License

MIT (see `LICENSE`).
