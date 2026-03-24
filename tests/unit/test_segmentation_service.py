from app.services.segmentation_service import SegmentationService


def test_three_sentences_gives_three_scenes():
    service = SegmentationService()
    result = service.segment("A. B. C.")
    assert len(result.scenes) == 3


def test_five_sentences_gives_five_scenes(sample_narrative):
    service = SegmentationService()
    result = service.segment(sample_narrative)
    assert result.total_scenes == 5


def test_single_sentence_gives_one_scene():
    service = SegmentationService()
    result = service.segment("One sentence only.")
    assert result.total_scenes == 1


def test_exceeds_max_scenes_truncated(monkeypatch):
    service = SegmentationService()
    monkeypatch.setattr("app.services.segmentation_service.settings.max_scenes", 8)
    text = " ".join([f"Sentence {idx}." for idx in range(1, 11)])
    result = service.segment(text)
    assert result.total_scenes <= 8


def test_scene_index_starts_at_one():
    service = SegmentationService()
    result = service.segment("First sentence. Second sentence.")
    assert result.scenes[0].index == 1


def test_empty_sentences_filtered():
    service = SegmentationService()
    result = service.segment("Hello. . World.")
    assert all(scene.original_text.strip() for scene in result.scenes)


def test_segmentation_method_returned():
    service = SegmentationService()
    result = service.segment("Hello world. Another sentence.")
    assert result.segmentation_method in ["nltk", "spacy", "regex", "fallback_full_text"]


def test_nltk_fallback_when_unavailable(mocker):
    service = SegmentationService()
    service._nltk_available = False
    mocker.patch.object(service, "_try_spacy_or_regex", return_value=(["A.", "B."], "regex"))
    result = service.segment("A. B.")
    assert result.total_scenes == 2


def test_regex_always_works():
    service = SegmentationService()
    output = service._segment_regex("Hello. World.")
    assert output == ["Hello.", "World."]
