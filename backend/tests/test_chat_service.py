from types import SimpleNamespace

import pytest

import chat_service


def tool_call(arguments):
    function = SimpleNamespace(name="send_email", arguments=arguments)
    return SimpleNamespace(id="call_1", function=function)


def response(content, calls=None):
    message = SimpleNamespace(content=content, tool_calls=calls)
    reason = "tool_calls" if calls else "stop"
    return SimpleNamespace(choices=[SimpleNamespace(finish_reason=reason, message=message)])


@pytest.fixture
def model(monkeypatch):
    # Answers with each queued response and records what it was sent.
    fake = SimpleNamespace(responses=[], choices=[])

    def get_model(**kwargs):
        fake.choices.append(kwargs["tool_choice"])
        return fake.responses.pop(0)

    monkeypatch.setattr(chat_service, "Model", lambda type: SimpleNamespace(get_model=get_model))
    monkeypatch.setattr(chat_service.tool, "handle_tool_call", lambda name, arguments: "sent")
    return fake


def test_tool_call_returns_the_tool_result(model):
    result = chat_service.run_tool_call(tool_call('{"subject": "a"}'))

    assert result == {"role": "tool", "tool_call_id": "call_1", "content": "sent"}


def test_tool_call_with_bad_arguments_still_replies(model):
    result = chat_service.run_tool_call(tool_call("{bad"))

    assert result["tool_call_id"] == "call_1"
    assert result["content"] == '{"error": "Invalid tool arguments"}'


def test_tool_result_is_sent_back_to_the_model(model):
    model.responses = [response(None, [tool_call("{}")]), response("done")]
    messages = []

    assert chat_service.generate_reply(messages) == "done"
    assert [message["role"] for message in messages] == ["assistant", "tool"]


def test_last_round_must_answer_in_text(model):
    model.responses = [response(None, [tool_call("{}")])] * 4 + [response("final")]

    assert chat_service.generate_reply([]) == "final"
    assert model.choices == ["auto"] * 4 + ["none"]


def test_run_chat_saves_both_messages(model, monkeypatch):
    saved = {}
    model.responses = [response("hello")]
    monkeypatch.setattr(chat_service.tool, "retrieve_context", lambda query: [])
    monkeypatch.setattr(chat_service, "load_conversation", lambda session_id: [])
    monkeypatch.setattr(chat_service, "save_conversation", saved.__setitem__)

    assert chat_service.run_chat("hi", "abc") == ("hello", "abc")
    assert [message["content"] for message in saved["abc"]] == ["hi", "hello"]
