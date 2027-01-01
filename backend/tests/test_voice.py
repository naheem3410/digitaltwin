from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

import chat_service
import server
from utilities.models import Model, ModelInterface


class FakeModel:
    transcript = "hello there"
    failure = None

    def __init__(self, type):
        pass

    def transcribe(self, audio):
        if FakeModel.failure:
            raise FakeModel.failure
        return FakeModel.transcript

    def get_model(self, **kwargs):
        message = SimpleNamespace(content="hi back", tool_calls=None)
        return SimpleNamespace(choices=[SimpleNamespace(finish_reason="stop", message=message)])


@pytest.fixture(autouse=True)
def saved(monkeypatch):
    # Replace OpenAI, retrieval and storage so tests stay offline.
    history = {}
    FakeModel.transcript = "hello there"
    FakeModel.failure = None
    monkeypatch.setattr(server, "Model", FakeModel)
    monkeypatch.setattr(chat_service, "Model", FakeModel)
    monkeypatch.setattr(chat_service.tool, "retrieve_context", lambda query: [])
    monkeypatch.setattr(chat_service, "load_conversation", lambda session_id: [])
    monkeypatch.setattr(chat_service, "save_conversation", history.__setitem__)
    server.limiter.reset()
    return history


client = TestClient(server.app)


def send_voice(data=b"audio", session_id=None):
    form = {"session_id": session_id} if session_id else {}
    return client.post("/voice", files={"audio": ("voice.webm", data, "audio/webm")}, data=form)


def test_voice_returns_transcript_and_reply(saved):
    response = send_voice(session_id="abc")

    assert response.status_code == 200
    assert response.json() == {"response": "hi back", "session_id": "abc", "transcript": "hello there"}
    assert saved["abc"][0]["content"] == "hello there"


@pytest.mark.parametrize("data, status, detail", [
    (b"", 422, "The recording is empty. Please record again."),
    (b"a" * 2_000_001, 413, "The recording is too large. Please record a shorter message."),
])
def test_bad_recording_is_rejected(data, status, detail):
    response = send_voice(data)

    assert response.status_code == status
    assert response.json()["detail"] == detail


@pytest.mark.parametrize("transcript, detail", [
    ("   ", "No speech was heard in your recording. Please record again."),
    ("a" * 2001, "Your message was not sent. It is longer than 2000 characters."),
])
def test_bad_transcript_is_not_sent(saved, transcript, detail):
    FakeModel.transcript = transcript

    response = send_voice()

    assert response.status_code == 422
    assert response.json()["detail"] == detail
    assert saved == {}


def test_transcription_failure_has_a_clear_message():
    FakeModel.failure = RuntimeError("openai down")

    response = send_voice()

    assert response.status_code == 502
    assert response.json()["detail"] == "Your recording could not be transcribed. Please try again."


def test_reply_failure_has_a_clear_message(monkeypatch):
    def fail(message, session_id):
        raise RuntimeError("model down")

    monkeypatch.setattr(server, "run_chat", fail)

    response = send_voice()

    assert response.status_code == 500
    assert response.json()["detail"] == "Your message was heard but a reply could not be generated."


def test_chat_and_voice_share_the_minute_limit():
    for _ in range(5):
        assert send_voice().status_code == 200
        assert client.post("/chat", json={"message": "hi"}).status_code == 200

    assert send_voice().status_code == 429
    assert client.post("/chat", json={"message": "hi"}).status_code == 429


def test_model_implements_the_interface():
    assert issubclass(Model, ModelInterface)
    with pytest.raises(TypeError):
        ModelInterface()


def test_transcribe_uses_gpt_transcribe():
    calls = []
    model = Model(type="openai")
    create = lambda **kwargs: calls.append(kwargs) or SimpleNamespace(text="spoken words")
    model.openai_client = SimpleNamespace(audio=SimpleNamespace(transcriptions=SimpleNamespace(create=create)))

    assert model.transcribe("file") == "spoken words"
    assert calls == [{"model": "gpt-transcribe", "file": "file"}]
