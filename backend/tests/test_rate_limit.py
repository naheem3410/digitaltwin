import time
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

import chat_service
import server


class FakeModel:
    def __init__(self, type):
        pass

    def get_model(self, **kwargs):
        message = SimpleNamespace(content="hello", tool_calls=None)
        return SimpleNamespace(choices=[SimpleNamespace(finish_reason="stop", message=message)])


@pytest.fixture
def clock(monkeypatch):
    now = [1_000_000.0]
    monkeypatch.setattr(time, "time", lambda: now[0])
    return now


@pytest.fixture(autouse=True)
def offline_app(monkeypatch):
    # Replace OpenAI, retrieval and storage so tests stay offline.
    monkeypatch.setattr(chat_service, "Model", FakeModel)
    monkeypatch.setattr(chat_service.tool, "retrieve_context", lambda query: [])
    monkeypatch.setattr(chat_service, "load_conversation", lambda session_id: [])
    monkeypatch.setattr(chat_service, "save_conversation", lambda session_id, messages: None)
    server.limiter.reset()


def visitor(ip):
    return TestClient(server.app, client=(ip, 50000))


def send(client, message="hi"):
    return client.post("/chat", json={"message": message})


def send_many(client, clock, count):
    # Moves past the minute window after each batch of 10.
    for sent in range(count):
        if sent and sent % 10 == 0:
            clock[0] += 61
        assert send(client).status_code == 200


def test_minute_limit_blocks_eleventh_message():
    client = visitor("10.0.0.1")
    for _ in range(10):
        assert send(client).status_code == 200

    response = send(client)

    assert response.status_code == 429
    assert response.json()["detail"] == "You are sending messages too quickly. Please wait a minute."


def test_minute_limit_resets(clock):
    client = visitor("10.0.0.1")
    for _ in range(10):
        send(client)
    assert send(client).status_code == 429

    clock[0] += 61

    assert send(client).status_code == 200


def test_visitors_have_separate_limits():
    first = visitor("10.0.0.1")
    for _ in range(11):
        send(first)

    assert send(visitor("10.0.0.2")).status_code == 200


def test_daily_limit_blocks_fifty_first_message(clock):
    client = visitor("10.0.0.1")
    send_many(client, clock, 50)
    clock[0] += 61

    response = send(client)

    assert response.status_code == 429
    assert response.json()["detail"] == "You have reached your daily message limit. Please try again tomorrow."


def test_global_daily_limit_blocks_every_visitor(clock):
    for number in range(10):
        send_many(visitor(f"10.0.1.{number}"), clock, 50)
        clock[0] += 61

    response = send(visitor("10.0.2.1"))

    assert response.status_code == 429
    assert response.json()["detail"] == "The daily chat limit has been reached. Please try again tomorrow."


def test_blocked_messages_do_not_use_global_limit(clock):
    flooder = visitor("10.0.0.1")
    for _ in range(600):
        send(flooder)

    assert send(visitor("10.0.0.2")).status_code == 200


def test_message_at_length_limit_is_accepted():
    assert send(visitor("10.0.0.1"), "a" * 2000).status_code == 200


def test_message_over_length_limit_is_rejected():
    response = send(visitor("10.0.0.1"), "a" * 2001)

    assert response.status_code == 422
    assert response.json()["detail"][0]["type"] == "string_too_long"


def test_health_is_not_limited():
    client = visitor("10.0.0.1")

    for _ in range(20):
        assert client.get("/health").status_code == 200
