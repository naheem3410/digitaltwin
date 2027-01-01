from typing import Optional

from pydantic import BaseModel, Field

from utilities.settings import Settings

settings = Settings()


class ChatRequest(BaseModel):
    message: str = Field(max_length=settings.max_message_length)
    session_id: Optional[str] = None


class ChatResponse(BaseModel):
    response: str
    session_id: str


class VoiceResponse(ChatResponse):
    transcript: str
