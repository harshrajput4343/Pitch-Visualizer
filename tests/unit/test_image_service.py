import asyncio
from pathlib import Path

from PIL import Image

from app.services.image_service import ImageService, PlaceholderProvider, PollinationsProvider


def test_pollinations_available():
    assert PollinationsProvider().is_available() is True


def test_placeholder_available():
    assert PlaceholderProvider().is_available() is True


def test_placeholder_creates_file(tmp_path: Path):
    provider = PlaceholderProvider()
    target = tmp_path / "out.png"
    asyncio.run(provider.generate("test prompt", target))
    assert target.exists()


def test_placeholder_file_is_valid_image(tmp_path: Path):
    provider = PlaceholderProvider()
    target = tmp_path / "valid.png"
    asyncio.run(provider.generate("test prompt", target))
    with Image.open(target) as image:
      assert image.size[0] > 0
      assert image.size[1] > 0


def test_pollinations_generates_file(mock_pollinations_response, tmp_path: Path):
    provider = PollinationsProvider()
    target = tmp_path / "pollinations.png"
    result = asyncio.run(provider.generate("test prompt", target))
    assert Path(result).exists()


def test_batch_returns_correct_count(mock_pollinations_response, tmp_path: Path):
    service = ImageService()
    results = asyncio.run(service.generate_batch(["p1", "p2", "p3"], tmp_path))
    assert len(results) == 3


def test_batch_all_files_created(mock_pollinations_response, tmp_path: Path):
    service = ImageService()
    results = asyncio.run(service.generate_batch(["p1", "p2", "p3"], tmp_path))
    assert all(Path(path).exists() for path, _ in results)


def test_provider_name_in_result(mock_pollinations_response, tmp_path: Path):
    service = ImageService()
    results = asyncio.run(service.generate_batch(["p1"], tmp_path))
    assert results[0][1] == "Pollinations"
