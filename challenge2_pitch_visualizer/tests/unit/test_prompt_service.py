from app.services.prompt_service import PromptService


def test_rule_based_returns_string():
    service = PromptService()
    result = service._enhance_with_rules("Maya entered the room.")
    assert isinstance(result, str)
    assert result


def test_rule_based_prompt_longer_than_input():
    service = PromptService()
    original = "Maya entered the room."
    enhanced = service._enhance_with_rules(original)
    assert len(enhanced) > len(original)


def test_style_suffix_appended_cinematic(mock_gemini_response):
    service = PromptService()
    service._gemini_model = object()
    result = service.enhance_prompt("A person walks.", "cinematic")
    assert "cinematic" in result.lower()


def test_style_suffix_appended_anime(mock_gemini_response):
    service = PromptService()
    service._gemini_model = object()
    result = service.enhance_prompt("A person walks.", "anime")
    assert "anime" in result.lower()


def test_style_suffix_appended_watercolor(mock_gemini_response):
    service = PromptService()
    service._gemini_model = object()
    result = service.enhance_prompt("A person walks.", "watercolor")
    assert "watercolor" in result.lower()


def test_fallback_to_rules_when_gemini_fails(mocker):
    service = PromptService()
    service._gemini_model = object()
    mocker.patch.object(service, "_enhance_with_gemini", side_effect=RuntimeError("boom"))
    result = service.enhance_prompt("Maya entered a room.", "cinematic")
    assert isinstance(result, str)
    assert len(result) > 0


def test_batch_same_count_as_input(mock_gemini_response):
    service = PromptService()
    service._gemini_model = object()
    prompts = service.enhance_batch(["a", "b", "c"], "cinematic")
    assert len(prompts) == 3


def test_morning_text_gets_morning_lighting():
    service = PromptService()
    result = service._enhance_with_rules("The morning sun rose.")
    assert "morning" in result.lower() or "golden" in result.lower()


def test_sad_text_gets_cold_lighting():
    service = PromptService()
    result = service._enhance_with_rules("She felt lost and lonely.")
    lowered = result.lower()
    assert "cold" in lowered or "blue" in lowered or "moody" in lowered
