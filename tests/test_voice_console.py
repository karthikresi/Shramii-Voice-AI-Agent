from app.api.routes import voice_console


def test_voice_console_has_native_speech_and_text_fallback():
    response = voice_console()
    body = response.body.decode("utf-8")

    assert response.status_code == 200
    assert "SpeechRecognition" in body
    assert "Type the request" in body
    assert "Browser speech recognition is unsupported here" in body
    assert "recognition.onerror" in body
    assert "speechSynthesis" in body
    assert "/workflow/run" in body
