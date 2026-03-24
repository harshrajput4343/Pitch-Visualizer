"""Image generation service with provider fallbacks and concurrency."""

from __future__ import annotations

from abc import ABC, abstractmethod
import asyncio
from pathlib import Path
import random
import uuid

import aiohttp

from app.core.config import settings
from app.core.logger import logger


class BaseImageProvider(ABC):
    """Abstract interface for image providers."""

    name: str = "base"

    @abstractmethod
    async def generate(self, prompt: str, output_path: Path) -> str:
        """Generate an image and save it to output_path."""

    @abstractmethod
    def is_available(self) -> bool:
        """Return True when provider can be used."""


class PollinationsProvider(BaseImageProvider):
    """Free Pollinations provider used as the primary image backend."""

    name = "Pollinations"

    def is_available(self) -> bool:
        """Pollinations requires no API key and is always considered available."""
        return True

    async def generate(self, prompt: str, output_path: Path) -> str:
        """Download image bytes from Pollinations and save to output_path."""
        import urllib.parse

        encoded_prompt = urllib.parse.quote(prompt, safe="")
        seed = random.randint(1, 999999)
        url = (
            f"{settings.pollinations_base_url}/{encoded_prompt}"
            f"?width={settings.image_width}"
            f"&height={settings.image_height}"
            f"&seed={seed}"
            f"&nologo=true"
            f"&model=flux"
        )

        timeout = aiohttp.ClientTimeout(total=settings.request_timeout)
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.get(url) as response:
                if response.status != 200:
                    raise RuntimeError(f"Pollinations returned {response.status}")
                content = await response.read()

        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_bytes(content)
        return str(output_path)


class PicsumProvider(BaseImageProvider):
    """Fallback provider using Picsum seeded random images (no API key)."""

    name = "Picsum"

    def is_available(self) -> bool:
        """Picsum requires no key and is always available when internet exists."""
        return True

    async def generate(self, prompt: str, output_path: Path) -> str:
        """Download a seeded image from Picsum and save to output_path."""
        import hashlib

        seed = hashlib.sha1(prompt.encode("utf-8")).hexdigest()[:16]
        url = (
            f"{settings.picsum_base_url}/{seed}"
            f"/{settings.image_width}/{settings.image_height}"
            "?grayscale=0"
        )

        timeout = aiohttp.ClientTimeout(total=settings.request_timeout)
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.get(url) as response:
                if response.status != 200:
                    raise RuntimeError(f"Picsum returned {response.status}")
                content = await response.read()

        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_bytes(content)
        return str(output_path)


class HuggingFaceImageProvider(BaseImageProvider):
    """HuggingFace SDXL image provider, used as fallback when token exists."""

    name = "HuggingFace"

    def is_available(self) -> bool:
        """Return availability based on HF token presence."""
        return settings.is_hf_configured()

    async def generate(self, prompt: str, output_path: Path) -> str:
        """Generate image using HF SDXL client in a worker thread."""

        def _sync_generate() -> str:
            from huggingface_hub import InferenceClient

            client = InferenceClient(
                model="stabilityai/stable-diffusion-xl-base-1.0",
                token=settings.hf_token,
            )
            image = client.text_to_image(prompt)
            output_path.parent.mkdir(parents=True, exist_ok=True)
            image.save(str(output_path))
            return str(output_path)

        return await asyncio.to_thread(_sync_generate)


class PlaceholderProvider(BaseImageProvider):
    """Pillow placeholder provider that always works without network."""

    name = "Placeholder"

    def is_available(self) -> bool:
        """Placeholder provider is always available."""
        return True

    async def generate(self, prompt: str, output_path: Path) -> str:
        """Create a gradient placeholder image with wrapped prompt text."""

        def _create_placeholder() -> str:
            from PIL import Image, ImageDraw, ImageFont
            import textwrap

            width, height = settings.image_width, settings.image_height
            image = Image.new("RGB", (width, height))
            draw = ImageDraw.Draw(image)

            for y in range(height):
                ratio = y / height
                r = int(10 + ratio * 10)
                g = int(10 + ratio * 10)
                b = int(26 + ratio * 36)
                for x in range(width):
                    image.putpixel((x, y), (r, g, b))

            try:
                font_large = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 22)
                font_small = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 16)
            except Exception:
                font_large = ImageFont.load_default()
                font_small = font_large

            draw.text((40, 30), "PITCH VISUALIZER", fill=(100, 180, 255), font=font_large)
            draw.line([(40, 70), (width - 40, 70)], fill=(60, 80, 140), width=1)
            wrapped = textwrap.fill(f'"{prompt}"', width=70)
            draw.text((40, 100), wrapped, fill=(220, 220, 240), font=font_small)
            draw.text((40, height - 40), "Generated by Pitch Visualizer", fill=(60, 80, 120), font=font_small)

            output_path.parent.mkdir(parents=True, exist_ok=True)
            image.save(str(output_path), "PNG")
            return str(output_path)

        return await asyncio.to_thread(_create_placeholder)


class ImageService:
    """Image generation orchestrator with provider fallback chain."""

    def __init__(self) -> None:
        """Initialize providers in priority order."""
        self.providers: list[BaseImageProvider] = [
            PollinationsProvider(),
            PicsumProvider(),
            HuggingFaceImageProvider(),
            PlaceholderProvider(),
        ]
        logger.info(
            "ImageService ready. Available providers: "
            f"{[provider.name for provider in self.providers if provider.is_available()]}"
        )

    def available_providers(self) -> list[str]:
        """Return names of currently available providers."""
        return [provider.name for provider in self.providers if provider.is_available()]

    async def generate(self, prompt: str, output_path: Path) -> tuple[str, str]:
        """Generate a single image with provider fallback."""
        for provider in self.providers:
            if not provider.is_available():
                continue
            try:
                path = await provider.generate(prompt, output_path)
                return path, provider.name
            except Exception as exc:
                logger.warning(f"{provider.name} failed: {exc}; trying next")
        raise RuntimeError("All image providers exhausted")

    async def generate_batch(self, prompts: list[str], output_dir: Path) -> list[tuple[str, str]]:
        """Generate all images concurrently using asyncio.gather."""
        short_id = str(uuid.uuid4())[:6]

        async def _generate_one(index: int, prompt: str) -> tuple[str, str]:
            filename = f"panel_{index + 1:02d}_{short_id}.png"
            output_path = output_dir / filename
            logger.info(f"Generating panel {index + 1}/{len(prompts)}")
            return await self.generate(prompt, output_path)

        tasks = [_generate_one(index, prompt) for index, prompt in enumerate(prompts)]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        final: list[tuple[str, str]] = []
        for index, result in enumerate(results):
            if isinstance(result, Exception):
                logger.error(f"Panel {index + 1} failed: {result}; using placeholder")
                placeholder = PlaceholderProvider()
                path = output_dir / f"panel_{index + 1:02d}_{short_id}_err.png"
                try:
                    placeholder_path = await placeholder.generate(prompts[index], path)
                    final.append((placeholder_path, "Placeholder"))
                except Exception:
                    final.append(("", "Error"))
            else:
                final.append(result)
        return final


__all__ = [
    "BaseImageProvider",
    "PollinationsProvider",
    "PicsumProvider",
    "HuggingFaceImageProvider",
    "PlaceholderProvider",
    "ImageService",
]
