"""Prompt engineering service with Gemini -> HF -> rules fallback."""

from __future__ import annotations

from app.core.config import settings
from app.core.logger import logger
from app.models.schemas import STYLE_MAP

GEMINI_SYSTEM_PROMPT = """You are a visual storytelling expert, cinematographer, and concept artist.
Your task: given ONE sentence from a narrative, create a vivid image generation prompt.

RULES:
- Describe the scene visually, not narratively.
- Include setting, lighting, mood, color palette, and camera angle.
- Be specific about subjects, appearance, expressions, and body language.
- Add atmosphere like time of day, weather, and environment details.
- Maximum 80 words.
- Do not include text, words, letters, or logos in the description.
- Do not include meta phrases like 'an image of'.
- Return only the visual prompt text.
"""

HF_PROMPT_TEMPLATE = (
    "[INST] You are a visual prompt engineer. Convert this sentence into a vivid, "
    "detailed image prompt under 80 words. Describe only visuals: setting, "
    "lighting, mood, subjects, camera angle. Return only the prompt.\n\n"
    "Sentence: {text} [/INST]"
)


class PromptService:
    """Enhance narrative sentences into image-ready prompts."""

    def __init__(self) -> None:
        """Initialize optional LLM clients."""
        self._gemini_model = None
        self._hf_client = None
        self._init_clients()

    def _init_clients(self) -> None:
        """Initialize Gemini and HuggingFace clients if configured."""
        if settings.is_gemini_configured():
            try:
                import google.generativeai as genai

                genai.configure(api_key=settings.gemini_api_key)
                self._gemini_model = genai.GenerativeModel(
                    model_name="gemini-1.5-flash",
                    system_instruction=GEMINI_SYSTEM_PROMPT,
                )
                logger.success("Gemini 1.5 Flash client initialized")
            except Exception as exc:
                logger.warning(f"Gemini init failed: {exc}")

        if settings.is_hf_configured():
            try:
                from huggingface_hub import InferenceClient

                self._hf_client = InferenceClient(
                    model="mistralai/Mistral-7B-Instruct-v0.2",
                    token=settings.hf_token,
                )
                logger.success("HuggingFace InferenceClient initialized")
            except Exception as exc:
                logger.warning(f"HuggingFace init failed: {exc}")

    def enhance_prompt(self, text: str, style: str) -> str:
        """Enhance one sentence into a visual prompt and append style suffix."""
        style_option = STYLE_MAP.get(style, STYLE_MAP["cinematic"])
        style_suffix = style_option.prompt_suffix
        base_prompt: str | None = None

        if self._gemini_model is not None:
            try:
                base_prompt = self._enhance_with_gemini(text)
            except Exception as exc:
                logger.warning(f"Gemini enhance failed: {exc}; trying HF")

        if base_prompt is None and self._hf_client is not None:
            try:
                base_prompt = self._enhance_with_hf(text)
            except Exception as exc:
                logger.warning(f"HF enhance failed: {exc}; using rules")

        if base_prompt is None:
            base_prompt = self._enhance_with_rules(text)

        return f"{base_prompt.strip()}, {style_suffix}"

    def _enhance_with_gemini(self, text: str) -> str:
        """Enhance prompt via Gemini model."""
        response = self._gemini_model.generate_content(f"Sentence: {text}")
        return response.text.strip()

    def _enhance_with_hf(self, text: str) -> str:
        """Enhance prompt via HuggingFace Mistral."""
        prompt = HF_PROMPT_TEMPLATE.format(text=text)
        response = self._hf_client.text_generation(
            prompt,
            max_new_tokens=150,
            temperature=0.7,
            stop_sequences=["</s>", "[INST]"],
        )
        return response.strip()

    def _enhance_with_rules(self, text: str) -> str:
        """Rule-based enhancement fallback that always works."""
        visual_descriptors = "highly detailed, professional quality, sharp focus"
        atmosphere = "atmospheric lighting, rich color palette"
        lowered = text.lower()

        if any(word in lowered for word in ["morning", "sunrise", "dawn", "early"]):
            lighting = "golden hour morning light, soft warm rays"
        elif any(word in lowered for word in ["night", "evening", "dark", "sunset"]):
            lighting = "dramatic night scene, city lights, deep shadows"
        elif any(word in lowered for word in ["happy", "joy", "celebrate", "success"]):
            lighting = "bright cheerful lighting, warm golden tones"
        elif any(word in lowered for word in ["sad", "lonely", "lost", "fail"]):
            lighting = "moody cold blue lighting, overcast sky"
        else:
            lighting = "natural diffused lighting, professional composition"

        return (
            f"A scene depicting: {text}. "
            f"{lighting}, {atmosphere}, {visual_descriptors}, wide establishing shot"
        )

    def enhance_batch(self, texts: list[str], style: str) -> list[str]:
        """Enhance a list of sentences into visual prompts."""
        prompts: list[str] = []
        total = len(texts)
        for index, text in enumerate(texts, 1):
            logger.info(f"Enhancing prompt {index}/{total}")
            prompts.append(self.enhance_prompt(text, style))
        return prompts


__all__ = ["PromptService", "GEMINI_SYSTEM_PROMPT", "HF_PROMPT_TEMPLATE"]
