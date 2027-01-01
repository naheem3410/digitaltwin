from types import SimpleNamespace

import pytest
import redis
from fastapi.testclient import TestClient

import chat_service
import server
from utilities import tools


class FakeRedis:
    def __init__(self):
        self.data = {}

    def get(self, key):
        return self.data.get(key)

    def set(self, key, value):
        self.data[key] = value


def fake_index(monkeypatch, info):
    index = SimpleNamespace(info=info)
    client = SimpleNamespace(ft=lambda name: index)
    monkeypatch.setattr(tools.redis.Redis, "from_url", lambda url: client)


def test_history_is_saved_to_redis(monkeypatch):
    fake = FakeRedis()
    monkeypatch.setattr(chat_service, "redis_client", fake)
    monkeypatch.setattr(chat_service, "USE_S3", False)
    messages = [{"role": "user", "content": "hi"}]

    chat_service.save_conversation("abc", messages)

    assert list(fake.data) == ["history:abc"]
    assert chat_service.load_conversation("abc") == messages
    assert chat_service.load_conversation("unknown") == []


def test_history_goes_to_s3_when_enabled(monkeypatch):
    uploads = []
    monkeypatch.setattr(chat_service, "USE_S3", True)
    monkeypatch.setattr(chat_service, "redis_client", None)
    s3 = SimpleNamespace(put_object=lambda **kwargs: uploads.append(kwargs["Key"]))
    monkeypatch.setattr(chat_service, "s3_client", s3, raising=False)

    chat_service.save_conversation("abc", [])

    assert uploads == ["abc.json"]


@pytest.mark.parametrize("num_docs, expected", [("0", False), ("3", True)])
def test_index_exists_only_when_it_has_chunks(monkeypatch, num_docs, expected):
    fake_index(monkeypatch, lambda: {"num_docs": num_docs})

    assert chat_service.tool.index_exists() is expected


def test_index_does_not_exist_when_redis_has_none(monkeypatch):
    def missing():
        raise redis.ResponseError("no such index")

    fake_index(monkeypatch, missing)

    assert chat_service.tool.index_exists() is False


def test_chunks_are_indexed_and_searched(monkeypatch):
    added, searches = [], []
    document = SimpleNamespace(page_content="chunk one")
    store = SimpleNamespace(
        add_texts=added.extend,
        similarity_search=lambda query, k: searches.append((query, k)) or [document],
    )
    monkeypatch.setattr(chat_service.tool, "get_vectorstore", lambda: store)

    chat_service.tool.create_embeddings(["chunk one"])

    assert added == ["chunk one"]
    assert chat_service.tool.retrieve_context("skills?") == ["chunk one"]
    assert searches == [("skills?", 10)]


@pytest.mark.parametrize("exists, expected", [(False, [["page"]]), (True, [])])
def test_startup_indexes_only_when_missing(monkeypatch, exists, expected):
    created = []
    monkeypatch.setattr(chat_service.tool, "index_exists", lambda: exists)
    monkeypatch.setattr(chat_service.tool, "read_pdf", lambda path: ["page"])
    monkeypatch.setattr(chat_service.tool, "create_embeddings", created.append)

    with TestClient(server.app):
        pass

    assert created == expected


def test_startup_fails_clearly_without_a_cv(monkeypatch, tmp_path):
    monkeypatch.setattr(chat_service.tool, "index_exists", lambda: False)
    monkeypatch.chdir(tmp_path)

    with pytest.raises(RuntimeError, match="No readable PDF found in data/knowledge"):
        chat_service.build_index_if_missing()


def test_unreachable_redis_returns_a_clear_message(monkeypatch):
    def unreachable(*args, **kwargs):
        raise redis.ConnectionError("refused")

    server.limiter.reset()
    monkeypatch.setattr(server.limiter.limiter, "hit", unreachable)

    response = TestClient(server.app).post("/chat", json={"message": "hi"})

    assert response.status_code == 503
    assert response.json()["detail"] == "The chat service cannot reach its database. Please try again shortly."
