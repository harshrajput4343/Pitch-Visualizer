from typing import Literal

from pydantic import BaseModel, Field, field_validator


class Scene(BaseModel):
    """Single storyboard scene/panel."""

    index: int
    original_text: str
    engineered_prompt: str
    image_path: str | None = None
    image_url: str | None = None
    image_provider: str | None = None
    status: str = "pending"


class SegmentationResult(BaseModel):
    """Result of narrative segmentation."""

    scenes: list[Scene]
    total_scenes: int
    segmentation_method: str


class StoryboardRequest(BaseModel):
    """Request payload for storyboard generation."""

    text: str = Field(..., min_length=20, max_length=2000)
    style: Literal["cinematic", "anime", "watercolor", "sketch"] = "cinematic"

    @field_validator("text")
    @classmethod
    def text_not_whitespace(cls, value: str) -> str:
        """Ensure text is not whitespace only."""
        if not value.strip():
            raise ValueError("text must not be empty or whitespace only")
        return value.strip()


class StoryboardResponse(BaseModel):
    """Response payload after storyboard generation."""

    storyboard_id: str
    scenes: list[Scene]
    total_scenes: int
    style: str
    processing_time_ms: float
    html_url: str
    stream_url: str


class StyleOption(BaseModel):
    """Available visual style metadata shown in UI."""

    id: str
    label: str
    description: str
    prompt_suffix: str
    preview_gradient: str


AVAILABLE_STYLES: list[StyleOption] = [
    StyleOption(
        id="cinematic",
        label="Cinematic",
        description="Dramatic film-like shots, anamorphic lens flare",
        prompt_suffix=(
            "cinematic film still, anamorphic lens, dramatic side lighting, "
            "shallow depth of field, 4K ultra-realistic, professional photography"
        ),
        preview_gradient="linear-gradient(135deg, #1a1a2e, #e94560)",
    ),
    StyleOption(
        id="anime",
        label="Anime",
        description="Vibrant Japanese animation, Studio Ghibli inspired",
        prompt_suffix=(
            "anime illustration, studio ghibli art style, vibrant saturated colors, "
            "detailed background, cel shading, beautiful anime scene"
        ),
        preview_gradient="linear-gradient(135deg, #0f3460, #e94560)",
    ),
    StyleOption(
        id="watercolor",
        label="Watercolor",
        description="Soft artistic painting with flowing colors",
        prompt_suffix=(
            "watercolor painting, soft wet edges, flowing colors, artistic illustration, "
            "painterly texture, high quality art, concept art"
        ),
        preview_gradient="linear-gradient(135deg, #2d6a4f, #74c69d)",
    ),
    StyleOption(
        id="sketch",
        label="Sketch",
        description="Hand-drawn pencil and charcoal look",
        prompt_suffix=(
            "detailed pencil sketch, charcoal drawing, hatching and cross-hatching, "
            "black and white illustration, fine linework, hand drawn"
        ),
        preview_gradient="linear-gradient(135deg, #3d3d3d, #a0a0a0)",
    ),
]

STYLE_MAP: dict[str, StyleOption] = {style.id: style for style in AVAILABLE_STYLES}


class StoryboardMeta(BaseModel):
    """Persisted storyboard metadata stored in storyboard.json."""

    storyboard_id: str
    scenes: list[Scene]
    total_scenes: int
    style: str
    processing_time_ms: float
    created_at: str


__all__ = [
    "Scene",
    "SegmentationResult",
    "StoryboardRequest",
    "StoryboardResponse",
    "StyleOption",
    "StoryboardMeta",
    "AVAILABLE_STYLES",
    "STYLE_MAP",
]
