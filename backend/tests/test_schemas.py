import pytest
from pydantic import ValidationError

from schemas import ChatRequest, VoiceResponse


def test_session_id_is_optional():
    assert ChatRequest(message="hi").session_id is None


def test_message_over_the_limit_is_rejected():
    with pytest.raises(ValidationError, match="string_too_long"):
        ChatRequest(message="a" * 2001)


def test_voice_response_requires_a_transcript():
    with pytest.raises(ValidationError, match="transcript"):
        VoiceResponse(response="hello", session_id="abc")
