import asyncio
from pathlib import Path
import re

from app.core.config import settings
from app.models.schemas import StoryboardRequest
from app.services.storyboard_service import StoryboardService


def test_full_pipeline_three_scenes(
    mock_pollinations_response,
    mock_gemini_response,
    tmp_storyboard_dir,
    monkeypatch,
):
    monkeypatch.setattr(settings, "output_dir", str(tmp_storyboard_dir))
    service = StoryboardService()
    service.prompt_svc._gemini_model = object()

    request = StoryboardRequest(
        text="The sun rose over the mountains. A traveller set off on a long journey. She reached the city by nightfall.",
        style="cinematic",
    )
    result = asyncio.run(service.generate(request))
    assert result.total_scenes == 3


def test_storyboard_json_saved(
    mock_pollinations_response,
    mock_gemini_response,
    tmp_storyboard_dir,
    monkeypatch,
):
    monkeypatch.setattr(settings, "output_dir", str(tmp_storyboard_dir))
    service = StoryboardService()
    service.prompt_svc._gemini_model = object()

    request = StoryboardRequest(
        text="Scene one starts. Scene two continues. Scene three ends.",
        style="cinematic",
    )
    result = asyncio.run(service.generate(request))
    json_file = tmp_storyboard_dir / result.storyboard_id / "storyboard.json"
    assert json_file.exists()


def test_all_images_created(
    mock_pollinations_response,
    mock_gemini_response,
    tmp_storyboard_dir,
    monkeypatch,
):
    monkeypatch.setattr(settings, "output_dir", str(tmp_storyboard_dir))
    service = StoryboardService()
    service.prompt_svc._gemini_model = object()

    request = StoryboardRequest(
        text="Scene one starts. Scene two continues. Scene three ends.",
        style="cinematic",
    )
    result = asyncio.run(service.generate(request))
    assert all(scene.image_path and Path(scene.image_path).exists() for scene in result.scenes)


def test_storyboard_id_is_uuid(
    mock_pollinations_response,
    mock_gemini_response,
    tmp_storyboard_dir,
    monkeypatch,
):
    monkeypatch.setattr(settings, "output_dir", str(tmp_storyboard_dir))
    service = StoryboardService()
    service.prompt_svc._gemini_model = object()

    request = StoryboardRequest(
        text="Scene one starts. Scene two continues. Scene three ends.",
        style="cinematic",
    )
    result = asyncio.run(service.generate(request))
    pattern = r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$"
    assert re.match(pattern, result.storyboard_id)


def test_html_url_format(
    mock_pollinations_response,
    mock_gemini_response,
    tmp_storyboard_dir,
    monkeypatch,
):
    monkeypatch.setattr(settings, "output_dir", str(tmp_storyboard_dir))
    service = StoryboardService()
    service.prompt_svc._gemini_model = object()

    request = StoryboardRequest(
        text="Scene one starts. Scene two continues. Scene three ends.",
        style="cinematic",
    )
    result = asyncio.run(service.generate(request))
    assert result.html_url == f"/storyboard/{result.storyboard_id}"


def test_stream_url_format(
    mock_pollinations_response,
    mock_gemini_response,
    tmp_storyboard_dir,
    monkeypatch,
):
    monkeypatch.setattr(settings, "output_dir", str(tmp_storyboard_dir))
    service = StoryboardService()
    service.prompt_svc._gemini_model = object()

    request = StoryboardRequest(
        text="Scene one starts. Scene two continues. Scene three ends.",
        style="cinematic",
    )
    result = asyncio.run(service.generate(request))
    assert result.stream_url == f"/stream/{result.storyboard_id}"
