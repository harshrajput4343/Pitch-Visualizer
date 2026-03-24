"""Narrative segmentation with NLTK -> spaCy -> regex fallback."""

from __future__ import annotations

import re

from app.core.config import settings
from app.core.logger import logger
from app.models.schemas import Scene, SegmentationResult


class SegmentationService:
    """Service for breaking narrative text into scenes."""

    def __init__(self) -> None:
        """Load optional NLP backends without raising failures."""
        self._nltk_available = False
        self._spacy_available = False
        self._nlp = None
        self._load_models()

    def _load_models(self) -> None:
        """Attempt to initialize NLTK and spaCy models."""
        try:
            import nltk
            from nltk.tokenize import sent_tokenize

            nltk.download("punkt", quiet=True)
            nltk.download("punkt_tab", quiet=True)
            sent_tokenize("Test sentence.")
            self._nltk_available = True
            logger.success("NLTK punkt tokenizer loaded")
        except Exception as exc:
            logger.warning(f"NLTK unavailable: {exc}")

        try:
            import spacy

            self._nlp = spacy.load("en_core_web_sm")
            self._spacy_available = True
            logger.success("spaCy en_core_web_sm loaded")
        except Exception as exc:
            logger.warning(
                "spaCy unavailable: "
                f"{exc} (use: python -m spacy download en_core_web_sm)"
            )

    def segment(self, text: str) -> SegmentationResult:
        """Segment narrative text into scenes using best available backend."""
        normalized = text.strip()

        if self._nltk_available:
            try:
                sentences = self._segment_nltk(normalized)
                method = "nltk"
            except Exception as exc:
                logger.warning(f"NLTK segment failed: {exc}; trying spaCy/regex")
                sentences, method = self._try_spacy_or_regex(normalized)
        else:
            sentences, method = self._try_spacy_or_regex(normalized)

        # NLTK can under-split ultra-short clauses (for example: "A. B. C.").
        # Prefer regex if it yields a more granular split for storyboard panels.
        regex_sentences = self._segment_regex(normalized)
        if len(regex_sentences) > len(sentences):
            sentences = regex_sentences
            method = "regex"

        sentences = [sentence.strip() for sentence in sentences if len(sentence.strip()) > 0]
        sentences = [sentence for sentence in sentences if len(sentence) > 1]
        sentences = sentences[: settings.max_scenes]

        if not sentences:
            sentences = [normalized]
            method = "fallback_full_text"

        scenes = [
            Scene(index=index + 1, original_text=sentence, engineered_prompt="", status="pending")
            for index, sentence in enumerate(sentences)
        ]

        return SegmentationResult(
            scenes=scenes,
            total_scenes=len(scenes),
            segmentation_method=method,
        )

    def _segment_nltk(self, text: str) -> list[str]:
        """Split sentences using NLTK punkt."""
        from nltk.tokenize import sent_tokenize

        return sent_tokenize(text)

    def _segment_spacy(self, text: str) -> list[str]:
        """Split sentences using spaCy sentence boundaries."""
        doc = self._nlp(text)
        return [str(sentence).strip() for sentence in doc.sents]

    def _segment_regex(self, text: str) -> list[str]:
        """Split sentences using regex punctuation boundaries."""
        sentences = re.split(r"(?<=[.!?])\s+", text.strip())
        return [sentence.strip() for sentence in sentences if sentence.strip()]

    def _try_spacy_or_regex(self, text: str) -> tuple[list[str], str]:
        """Try spaCy first, then regex fallback."""
        if self._spacy_available:
            try:
                return self._segment_spacy(text), "spacy"
            except Exception as exc:
                logger.warning(f"spaCy segment failed: {exc}; using regex")
        return self._segment_regex(text), "regex"


__all__ = ["SegmentationService"]
