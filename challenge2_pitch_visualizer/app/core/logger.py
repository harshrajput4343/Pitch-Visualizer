from pathlib import Path
import sys

from loguru import logger

from app.core.config import settings


def configure_logger() -> None:
    """Configure loguru for console and rotating file logging."""
    log_dir = Path("logs")
    log_dir.mkdir(parents=True, exist_ok=True)

    logger.remove()
    logger.add(
        sys.stdout,
        colorize=True,
        level=settings.log_level.upper(),
        format="<green>{time:YYYY-MM-DD HH:mm:ss.SSS}</green> | <level>{level: <8}</level> | <cyan>{name}:{function}:{line}</cyan> | <level>{message}</level>",
    )
    logger.add(
        log_dir / "app.log",
        level=settings.log_level.upper(),
        rotation="10 MB",
        retention="7 days",
        enqueue=True,
        format="{time:YYYY-MM-DD HH:mm:ss.SSS} | {level: <8} | {name}:{function}:{line} | {message}",
    )


configure_logger()

__all__ = ["logger", "configure_logger"]
