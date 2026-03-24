from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.routes import router
from app.core.config import settings
from app.core.logger import logger


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application startup and shutdown lifecycle hooks."""
    logger.info("Pitch Visualizer starting")
    logger.info(f"Port: {settings.app_port}")
    logger.info(f"Output dir: {settings.output_path}")
    logger.info(
        "Gemini: "
        + ("configured" if settings.is_gemini_configured() else "not configured (rule-based fallback)")
    )
    logger.info("HF Token: " + ("configured" if settings.is_hf_configured() else "not configured"))
    logger.info(f"Max scenes: {settings.max_scenes}")
    settings.output_path.mkdir(parents=True, exist_ok=True)
    logger.success("Pitch Visualizer ready")
    yield
    logger.info("Pitch Visualizer shutting down")


app = FastAPI(
    title="The Pitch Visualizer",
    description="Narrative text to AI-generated visual storyboard",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router)


@app.exception_handler(422)
async def validation_error(request: Request, exc: Exception) -> JSONResponse:
    """Normalize 422 validation errors."""
    detail = exc.errors() if hasattr(exc, "errors") else str(exc)
    return JSONResponse(status_code=422, content={"detail": detail})


@app.exception_handler(500)
async def server_error(request: Request, exc: Exception) -> JSONResponse:
    """Normalize 500 responses."""
    logger.error(f"500 error: {exc}")
    return JSONResponse(status_code=500, content={"detail": "Internal server error"})


__all__ = ["app"]
