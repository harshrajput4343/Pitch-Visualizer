"""API routes for The Pitch Visualizer."""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
import json
from pathlib import Path
import re
from uuid import uuid4

from fastapi import APIRouter, BackgroundTasks, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, StreamingResponse
from fastapi.templating import Jinja2Templates

from app.core.config import settings
from app.core.logger import logger
from app.models.schemas import AVAILABLE_STYLES, STYLE_MAP, StoryboardRequest, StoryboardResponse
from app.services.storyboard_service import StoryboardService

router = APIRouter()
templates = Jinja2Templates(directory="app/templates")
storyboard_service = StoryboardService()

_stream_events: dict[str, list[dict]] = {}
_stream_complete: dict[str, bool] = {}
_stream_lock = asyncio.Lock()


def _is_valid_storyboard_id(storyboard_id: str) -> bool:
    return bool(
        re.match(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$", storyboard_id)
    )


@router.get("/", response_class=HTMLResponse)
async def home(request: Request) -> HTMLResponse:
    """Render the main page with style options."""
    return templates.TemplateResponse("index.html", {"request": request, "styles": AVAILABLE_STYLES})


@router.post("/generate", response_model=StoryboardResponse)
async def generate_storyboard(body: StoryboardRequest) -> StoryboardResponse:
    """Generate a storyboard synchronously and return full JSON response."""
    try:
        logger.info(f"/generate style={body.style} length={len(body.text)}")
        return await storyboard_service.generate(body)
    except Exception as exc:
        logger.exception(f"Pipeline failed: {exc}")
        raise HTTPException(status_code=500, detail=f"Generation failed: {exc}") from exc


async def _append_stream_event(storyboard_id: str, event: dict) -> None:
    """Safely append one event to the in-memory SSE event store."""
    async with _stream_lock:
        _stream_events.setdefault(storyboard_id, []).append(event)


async def _run_stream_generation(storyboard_id: str, request: StoryboardRequest) -> None:
    """Background task to generate storyboard while recording stream events."""

    async def _emit(event: dict) -> None:
        await _append_stream_event(storyboard_id, event)

    try:
        await storyboard_service.generate_streaming(request=request, storyboard_id=storyboard_id, on_event=_emit)
    except Exception as exc:
        await _append_stream_event(storyboard_id, {"type": "error", "message": str(exc)})
        logger.exception(f"Streaming generation failed for {storyboard_id}: {exc}")
    finally:
        async with _stream_lock:
            _stream_complete[storyboard_id] = True


@router.post("/generate/stream")
async def generate_storyboard_stream(body: StoryboardRequest, background_tasks: BackgroundTasks) -> dict:
    """Start generation in background and return stream metadata immediately."""
    storyboard_id = str(uuid4())
    async with _stream_lock:
        _stream_events[storyboard_id] = [{"type": "progress", "step": "queued"}]
        _stream_complete[storyboard_id] = False

    background_tasks.add_task(_run_stream_generation, storyboard_id, body)
    return {
        "storyboard_id": storyboard_id,
        "stream_url": f"/stream/{storyboard_id}",
        "html_url": f"/storyboard/{storyboard_id}",
    }


@router.get("/stream/{storyboard_id}")
async def stream_storyboard(storyboard_id: str) -> StreamingResponse:
    """SSE endpoint streaming panel/progress events for one storyboard."""
    if not _is_valid_storyboard_id(storyboard_id):
        raise HTTPException(status_code=400, detail="Invalid storyboard ID")

    async def event_generator():
        index = 0
        waited = 0
        while True:
            async with _stream_lock:
                events = list(_stream_events.get(storyboard_id, []))
                complete = _stream_complete.get(storyboard_id, False)

            while index < len(events):
                event = events[index]
                index += 1
                yield f"data: {json.dumps(event)}\n\n"

            if complete and index >= len(events):
                break

            # Fallback: if not in-memory yet, try persisted storyboard for non-stream generation.
            if waited % 2 == 0:
                meta = storyboard_service.load_storyboard(storyboard_id)
                if meta is not None:
                    for scene in meta.scenes:
                        yield f"data: {json.dumps({'type': 'panel', 'scene': scene.model_dump()})}\n\n"
                    yield (
                        "data: "
                        + json.dumps(
                            {
                                "type": "complete",
                                "html_url": f"/storyboard/{storyboard_id}",
                                "stream_url": f"/stream/{storyboard_id}",
                                "total": meta.total_scenes,
                                "processing_time_ms": meta.processing_time_ms,
                            }
                        )
                        + "\n\n"
                    )
                    return

            waited += 1
            await asyncio.sleep(0.5)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
            "Connection": "keep-alive",
        },
    )


@router.get("/storyboard/{storyboard_id}", response_class=HTMLResponse)
async def view_storyboard(storyboard_id: str, request: Request) -> HTMLResponse:
    """Render a storyboard from persisted storyboard.json data."""
    meta = storyboard_service.load_storyboard(storyboard_id)
    if meta is None:
        raise HTTPException(status_code=404, detail="Storyboard not found")

    style_option = STYLE_MAP.get(meta.style, STYLE_MAP["cinematic"])
    return templates.TemplateResponse(
        "storyboard.html",
        {
            "request": request,
            "meta": meta,
            "style_option": style_option,
            "storyboard_id": storyboard_id,
        },
    )


@router.get("/image/{storyboard_id}/{filename}")
async def get_image(storyboard_id: str, filename: str) -> FileResponse:
    """Serve generated image files with strict input validation."""
    if not _is_valid_storyboard_id(storyboard_id):
        raise HTTPException(status_code=400, detail="Invalid storyboard ID")

    if not re.match(r"^panel_\d{2}_[a-zA-Z0-9_]+\.(png|jpg|jpeg)$", filename):
        raise HTTPException(status_code=400, detail="Invalid filename")

    file_path = settings.output_path / storyboard_id / filename
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="Image not found")

    media_type = "image/png"
    if filename.lower().endswith((".jpg", ".jpeg")):
        media_type = "image/jpeg"

    return FileResponse(path=str(file_path), media_type=media_type, filename=filename)


@router.get("/health")
async def health() -> dict:
    """Health endpoint reporting provider configuration status."""
    return {
        "status": "healthy",
        "gemini_configured": settings.is_gemini_configured(),
        "hf_configured": settings.is_hf_configured(),
        "pollinations_available": True,
        "image_providers": storyboard_service.image_svc.available_providers(),
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


__all__ = ["router"]
