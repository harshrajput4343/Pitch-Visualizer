"""Pipeline orchestration service for text-to-storyboard generation."""

from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
import re
import time
from typing import Awaitable, Callable
from uuid import uuid4

from app.core.config import settings
from app.core.logger import logger
from app.models.schemas import (
    Scene,
    StoryboardMeta,
    StoryboardRequest,
    StoryboardResponse,
)
from app.services.image_service import ImageService
from app.services.prompt_service import PromptService
from app.services.segmentation_service import SegmentationService


class StoryboardService:
    """Coordinates segmentation, prompt engineering, image generation, and persistence."""

    def __init__(self) -> None:
        """Initialize sub-services."""
        self.segmentation = SegmentationService()
        self.prompt_svc = PromptService()
        self.image_svc = ImageService()
        logger.info("StoryboardService initialized")

    async def generate(self, request: StoryboardRequest) -> StoryboardResponse:
        """Run full pipeline and return final storyboard response."""
        start_time = time.perf_counter()
        storyboard_id = str(uuid4())
        output_dir = settings.output_path / storyboard_id
        output_dir.mkdir(parents=True, exist_ok=True)

        segmentation = self.segmentation.segment(request.text)
        original_texts = [scene.original_text for scene in segmentation.scenes]
        enhanced_prompts = self.prompt_svc.enhance_batch(original_texts, request.style)
        image_results = await self.image_svc.generate_batch(enhanced_prompts, output_dir)

        scenes: list[Scene] = []
        for index, (scene, prompt, (image_path, provider_name)) in enumerate(
            zip(segmentation.scenes, enhanced_prompts, image_results)
        ):
            image_name = Path(image_path).name if image_path else ""
            scenes.append(
                Scene(
                    index=index + 1,
                    original_text=scene.original_text,
                    engineered_prompt=prompt,
                    image_path=image_path,
                    image_url=f"/image/{storyboard_id}/{image_name}" if image_name else None,
                    image_provider=provider_name,
                    status="done" if image_path else "error",
                )
            )

        elapsed_ms = (time.perf_counter() - start_time) * 1000
        meta = StoryboardMeta(
            storyboard_id=storyboard_id,
            scenes=scenes,
            total_scenes=len(scenes),
            style=request.style,
            processing_time_ms=round(elapsed_ms, 2),
            created_at=datetime.now(timezone.utc).isoformat(),
        )
        self._save_storyboard(storyboard_id, output_dir, meta)

        return StoryboardResponse(
            storyboard_id=storyboard_id,
            scenes=scenes,
            total_scenes=len(scenes),
            style=request.style,
            processing_time_ms=round(elapsed_ms, 2),
            html_url=f"/storyboard/{storyboard_id}",
            stream_url=f"/stream/{storyboard_id}",
        )

    async def generate_streaming(
        self,
        request: StoryboardRequest,
        storyboard_id: str,
        on_event: Callable[[dict], Awaitable[None]],
    ) -> None:
        """Run pipeline while emitting progress and panel events for SSE."""
        start_time = time.perf_counter()
        output_dir = settings.output_path / storyboard_id
        output_dir.mkdir(parents=True, exist_ok=True)

        await on_event({"type": "progress", "step": "segmenting"})
        segmentation = self.segmentation.segment(request.text)

        await on_event({"type": "progress", "step": "enhancing"})
        original_texts = [scene.original_text for scene in segmentation.scenes]
        enhanced_prompts = self.prompt_svc.enhance_batch(original_texts, request.style)

        await on_event({"type": "progress", "step": "generating"})
        scenes: list[Scene] = []
        for index, (scene, prompt) in enumerate(zip(segmentation.scenes, enhanced_prompts), 1):
            filename = f"panel_{index:02d}_{storyboard_id[:6]}.png"
            image_path, provider_name = await self.image_svc.generate(prompt, output_dir / filename)
            image_name = Path(image_path).name if image_path else ""
            rendered_scene = Scene(
                index=index,
                original_text=scene.original_text,
                engineered_prompt=prompt,
                image_path=image_path,
                image_url=f"/image/{storyboard_id}/{image_name}" if image_name else None,
                image_provider=provider_name,
                status="done" if image_path else "error",
            )
            scenes.append(rendered_scene)
            await on_event({"type": "panel", "scene": rendered_scene.model_dump()})

        elapsed_ms = (time.perf_counter() - start_time) * 1000
        meta = StoryboardMeta(
            storyboard_id=storyboard_id,
            scenes=scenes,
            total_scenes=len(scenes),
            style=request.style,
            processing_time_ms=round(elapsed_ms, 2),
            created_at=datetime.now(timezone.utc).isoformat(),
        )
        self._save_storyboard(storyboard_id, output_dir, meta)

        await on_event(
            {
                "type": "complete",
                "html_url": f"/storyboard/{storyboard_id}",
                "stream_url": f"/stream/{storyboard_id}",
                "total": len(scenes),
                "processing_time_ms": round(elapsed_ms, 2),
            }
        )

    def _save_storyboard(self, storyboard_id: str, output_dir: Path, meta: StoryboardMeta) -> None:
        """Persist storyboard metadata to disk for rendering route."""
        json_path = output_dir / "storyboard.json"
        json_path.write_text(meta.model_dump_json(indent=2), encoding="utf-8")
        logger.debug(f"Storyboard persisted: {storyboard_id} -> {json_path}")

    def load_storyboard(self, storyboard_id: str) -> StoryboardMeta | None:
        """Load persisted storyboard metadata from disk."""
        if not re.match(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$", storyboard_id):
            return None

        json_path = settings.output_path / storyboard_id / "storyboard.json"
        if not json_path.exists():
            return None

        try:
            payload = json.loads(json_path.read_text(encoding="utf-8"))
            return StoryboardMeta(**payload)
        except Exception as exc:
            logger.error(f"Failed to load storyboard {storyboard_id}: {exc}")
            return None


__all__ = ["StoryboardService"]
