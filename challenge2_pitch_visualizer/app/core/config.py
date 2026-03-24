from pathlib import Path

from pydantic import computed_field
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Application configuration loaded from environment variables."""

    gemini_api_key: str = ""
    hf_token: str = ""

    pollinations_base_url: str = "https://image.pollinations.ai/prompt"
    picsum_base_url: str = "https://picsum.photos/seed"
    image_width: int = 1024
    image_height: int = 576
    image_style: str = "cinematic photography, dramatic lighting, high detail, 4K"

    app_env: str = "development"
    app_host: str = "0.0.0.0"
    app_port: int = 8001
    log_level: str = "INFO"
    output_dir: str = "outputs/storyboards"
    max_text_length: int = 2000
    max_scenes: int = 8
    request_timeout: int = 30

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}

    @computed_field
    @property
    def output_path(self) -> Path:
        """Resolved output path. Ensures directory exists on access."""
        path = Path(self.output_dir)
        path.mkdir(parents=True, exist_ok=True)
        return path

    def is_gemini_configured(self) -> bool:
        """Return True when Gemini API key is configured."""
        return bool(self.gemini_api_key and self.gemini_api_key.strip())

    def is_hf_configured(self) -> bool:
        """Return True when HuggingFace token is configured."""
        return bool(self.hf_token and self.hf_token.strip())


settings = Settings()

__all__ = ["Settings", "settings"]
