import re


def test_home_returns_200(test_client):
    response = test_client.get("/")
    assert response.status_code == 200
    assert "text/html" in response.headers.get("content-type", "")


def test_home_contains_styles(test_client):
    response = test_client.get("/")
    body = response.text.lower()
    assert "cinematic" in body
    assert "anime" in body


def test_generate_returns_200(test_client, mock_pollinations_response, mock_gemini_response):
    payload = {
        "text": "A young engineer enters the lab. She activates old machines. The screens light up in the dark.",
        "style": "cinematic",
    }
    response = test_client.post("/generate", json=payload)
    assert response.status_code == 200


def test_generate_returns_scenes(test_client, mock_pollinations_response, mock_gemini_response):
    payload = {
        "text": "A young engineer enters the lab. She activates old machines. The screens light up in the dark.",
        "style": "cinematic",
    }
    response = test_client.post("/generate", json=payload)
    data = response.json()
    assert isinstance(data["scenes"], list)
    assert len(data["scenes"]) > 0


def test_generate_returns_storyboard_id(test_client, mock_pollinations_response, mock_gemini_response):
    payload = {
        "text": "A young engineer enters the lab. She activates old machines. The screens light up in the dark.",
        "style": "cinematic",
    }
    response = test_client.post("/generate", json=payload)
    value = response.json().get("storyboard_id", "")
    assert re.match(r"^[0-9a-f-]{36}$", value)


def test_generate_returns_html_url(test_client, mock_pollinations_response, mock_gemini_response):
    payload = {
        "text": "A young engineer enters the lab. She activates old machines. The screens light up in the dark.",
        "style": "cinematic",
    }
    response = test_client.post("/generate", json=payload)
    assert response.json()["html_url"].startswith("/storyboard/")


def test_generate_returns_stream_url(test_client, mock_pollinations_response, mock_gemini_response):
    payload = {
        "text": "A young engineer enters the lab. She activates old machines. The screens light up in the dark.",
        "style": "cinematic",
    }
    response = test_client.post("/generate", json=payload)
    assert response.json()["stream_url"].startswith("/stream/")


def test_storyboard_page_renders(test_client, saved_storyboard):
    response = test_client.get(f"/storyboard/{saved_storyboard}")
    assert response.status_code == 200
    assert "text/html" in response.headers.get("content-type", "")


def test_image_endpoint_serves_file(test_client, saved_storyboard):
    response = test_client.get(f"/image/{saved_storyboard}/panel_01_abc123.png")
    assert response.status_code == 200


def test_empty_text_returns_422(test_client):
    response = test_client.post("/generate", json={"text": "", "style": "cinematic"})
    assert response.status_code == 422


def test_invalid_style_returns_422(test_client):
    response = test_client.post(
        "/generate",
        json={
            "text": "A young engineer enters the lab. She activates old machines. The screens light up in the dark.",
            "style": "oil_painting",
        },
    )
    assert response.status_code == 422
