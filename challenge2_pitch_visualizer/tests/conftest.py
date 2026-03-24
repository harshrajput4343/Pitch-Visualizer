from pathlib import Path
import uuid

import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import app
from app.models.schemas import Scene, StoryboardMeta


@pytest.fixture(scope="session")
def test_client() -> TestClient:
    """Create FastAPI test client."""
    with TestClient(app) as client:
        yield client


@pytest.fixture
def sample_narrative() -> str:
    """Provide a multi-sentence narrative fixture."""
    return (
        "A young engineer named Maya discovers a forgotten AI lab deep in the forest. "
        "She boots up an ancient machine that begins to speak in whispers. "
        "Together they uncover a secret that changes the world forever. "
        "Maya must choose between power and compassion. "
        "Her decision echoes through generations."
    )


@pytest.fixture
def short_narrative() -> str:
    """Provide a short three-sentence narrative."""
    return (
        "The sun rose over the mountains. "
        "A traveller set off on a long journey. "
        "She reached the city by nightfall."
    )


@pytest.fixture
def mock_gemini_response(mocker):
    """Mock Gemini response to keep tests deterministic."""
    return mocker.patch(
        "app.services.prompt_service.PromptService._enhance_with_gemini",
        return_value="A lone figure stands in golden hour light, dramatic shadows, cinematic",
    )


@pytest.fixture
def mock_pollinations_response(mocker):
    """Mock Pollinations generation to write a tiny valid PNG."""
    png_bytes = (
        b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01"
        b"\x00\x00\x00\x01\x08\x02\x00\x00\x00\x90wS\xde\x00\x00"
        b"\x00\x0cIDATx\x9cc\xf8\x0f\x00\x00\x01\x01\x00\x05\x18"
        b"\xd8N\x00\x00\x00\x00IEND\xaeB`\x82"
    )

    async def _fake_generate(self, prompt, output_path):
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        Path(output_path).write_bytes(png_bytes)
        return str(output_path)

    return mocker.patch("app.services.image_service.PollinationsProvider.generate", new=_fake_generate)


@pytest.fixture
def tmp_storyboard_dir(tmp_path: Path) -> Path:
    """Temporary storyboard output directory."""
    directory = tmp_path / "storyboards"
    directory.mkdir(parents=True, exist_ok=True)
    return directory


@pytest.fixture
def saved_storyboard(tmp_storyboard_dir: Path, monkeypatch) -> str:
    """Create one fake persisted storyboard for route tests."""
    storyboard_id = str(uuid.uuid4())
    storyboard_dir = tmp_storyboard_dir / storyboard_id
    storyboard_dir.mkdir(parents=True, exist_ok=True)

    image_file = storyboard_dir / "panel_01_abc123.png"
    image_file.write_bytes(b"PNG")

    meta = StoryboardMeta(
        storyboard_id=storyboard_id,
        scenes=[
            Scene(
                index=1,
                original_text="Test scene",
                engineered_prompt="Test prompt",
                image_url=f"/image/{storyboard_id}/panel_01_abc123.png",
                image_path=str(image_file),
                image_provider="Placeholder",
                status="done",
            )
        ],
        total_scenes=1,
        style="cinematic",
        processing_time_ms=1234.5,
        created_at="2024-01-01T00:00:00+00:00",
    )
    (storyboard_dir / "storyboard.json").write_text(meta.model_dump_json(indent=2), encoding="utf-8")

    monkeypatch.setattr(settings, "output_dir", str(tmp_storyboard_dir))
    return storyboard_id
