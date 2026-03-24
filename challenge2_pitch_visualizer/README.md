PITCH VISUALIZER
================

+----------------------+ +----------------------+ +----------------------+ +----------------------+
| Python 3.11          | | FastAPI              | | License: MIT         | | Docker Ready         |
+----------------------+ +----------------------+ +----------------------+ +----------------------+

Overview
--------
The Pitch Visualizer is a production-grade FastAPI service that turns plain narrative text into a coherent, multi-panel visual storyboard. A single request runs segmentation, prompt engineering, image generation, and storyboard rendering, then serves results through shareable HTML pages and image endpoints.

The pipeline is resilient by design. Every external integration is optional and has layered fallbacks: NLTK to spaCy to regex for segmentation, Gemini to HuggingFace Mistral to rule-based prompt enhancement, and Pollinations to HuggingFace SDXL to Pillow placeholders for image output. This means the system runs end-to-end with zero API keys.

The implementation exceeds baseline challenge requirements by adding style consistency controls, user-selectable visual styles, LLM-assisted prompt refinement, and real-time SSE panel streaming so users see storyboard panels appear progressively.

Features
--------
- NLP sentence segmentation: NLTK -> spaCy -> regex
- LLM prompt engineering: Gemini -> HuggingFace Mistral -> rule-based fallback
- AI image generation: Pollinations FREE -> HuggingFace SDXL -> Placeholder
- Four user-selectable styles: cinematic, anime, watercolor, sketch
- Visual consistency via style suffix on every engineered prompt
- Real-time SSE streaming for panel-by-panel updates
- Shareable storyboard HTML pages
- Dockerized and Render deployment ready
- Full unit, integration, and API test coverage

Architecture
------------
Client UI
  -> POST /generate or POST /generate/stream
    -> StoryboardService
      -> SegmentationService (NLTK -> spaCy -> regex)
      -> PromptService (Gemini -> HF Mistral -> rules)
      -> ImageService (Pollinations -> HF SDXL -> Placeholder)
      -> Persist outputs/storyboards/{storyboard_id}/storyboard.json
  -> GET /stream/{id} SSE events
  -> GET /storyboard/{id} HTML view
  -> GET /image/{id}/{file} image file

Quick Start
-----------
1. Clone repository.
2. Create virtual environment.
3. Install dependencies with pip install -r requirements.txt.
4. Download spaCy model: python -m spacy download en_core_web_sm.
5. Copy .env.example to .env.
6. Run server: uvicorn app.main:app --port 8001 --reload.
7. Open http://localhost:8001.
8. Optional: set GEMINI_API_KEY to improve prompt quality.

API Reference
-------------
GET /
- Returns main HTML input UI.

POST /generate
- Request JSON:
  {
    "text": "Narrative with at least 20 characters.",
    "style": "cinematic"
  }
- Response JSON includes storyboard_id, scenes, html_url, stream_url.

POST /generate/stream
- Starts generation in background for SSE flow.
- Returns storyboard_id, stream_url, html_url immediately.

GET /stream/{storyboard_id}
- SSE endpoint with events:
  - progress
  - panel
  - complete
  - error

GET /storyboard/{storyboard_id}
- Renders storyboard page from persisted storyboard.json.

GET /image/{storyboard_id}/{filename}
- Serves generated image file.

GET /health
- Returns health status and provider configuration.

Prompt Engineering Methodology
------------------------------
The service treats prompt engineering as a separate capability from segmentation. Instead of using raw narrative sentences, each sentence is transformed into a visual instruction that includes cinematic detail: setting, lighting, mood, composition, subject behavior, and atmosphere. This directly improves image model output quality and aligns with challenge scoring criteria.

Gemini 1.5 Flash is the primary enhancer because it offers strong generation quality with low latency and a practical free-tier envelope. The system prompt constrains output shape to avoid verbose or meta responses and to keep each prompt under 80 words. This tight framing improves consistency and keeps prompts actionable for image generators.

If Gemini is unavailable, the pipeline falls back to HuggingFace Mistral with an instruction template tuned for visual language. If both external LLM options are unavailable, a deterministic rule-based enhancer still adds meaningful visual context by inferring mood and lighting cues from keywords.

Visual Consistency Approach
---------------------------
A style suffix is appended to every engineered prompt, regardless of which enhancement backend produced the base text. This is the key consistency mechanism that keeps panels aligned in artistic direction across a storyboard. The style suffix includes texture, lens, rendering, and palette guidance tailored to the selected style.

Available styles:
- cinematic
- anime
- watercolor
- sketch

SSE Streaming Implementation
----------------------------
The dynamic UI uses EventSource with the /stream/{storyboard_id} endpoint and receives server-sent events as JSON payloads. For stream-first generation, /generate/stream starts a background task that emits progress updates and panel events into an in-memory event store. The stream endpoint polls this store and yields events in SSE format until completion.

This supports true panel-by-panel rendering in the frontend, where each panel card is inserted into the grid as it arrives, instead of waiting for a full response.

Running Tests
-------------
- pytest tests/unit/ -v
- pytest tests/integration/ -v
- pytest tests/api/ -v
- pytest --cov=app tests/

Docker and Render Deployment
----------------------------
Docker:
- Build: docker build -t pitch-visualizer .
- Run: docker run -p 8001:8001 pitch-visualizer

Docker Compose:
- docker compose up --build

Render:
- Use included render.yaml.
- Set optional GEMINI_API_KEY and HF_TOKEN in Render dashboard.
- Persistent disk is mounted at /app/outputs.

Environment Variables
---------------------
- GEMINI_API_KEY: optional, enables Gemini prompt enhancement
- HF_TOKEN: optional, enables HF prompt and image fallbacks
- POLLINATIONS_BASE_URL: default Pollinations endpoint
- IMAGE_WIDTH: output width
- IMAGE_HEIGHT: output height
- IMAGE_STYLE: global style hint
- APP_ENV: development or production
- APP_HOST: app bind host
- APP_PORT: app port, default 8001
- LOG_LEVEL: logger level
- OUTPUT_DIR: storyboard output root
- MAX_TEXT_LENGTH: request text cap
- MAX_SCENES: segmentation cap
- REQUEST_TIMEOUT: outbound request timeout seconds
