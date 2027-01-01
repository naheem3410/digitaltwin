import os
from contextlib import asynccontextmanager
from typing import Optional

import redis
from dotenv import load_dotenv
from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from slowapi import Limiter
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

from chat_service import USE_S3, build_index_if_missing, load_conversation, run_chat
from schemas import ChatRequest, ChatResponse, VoiceResponse
from utilities.models import Model
from utilities.settings import Settings

load_dotenv()


@asynccontextmanager
async def lifespan(app: FastAPI):
    build_index_if_missing()
    yield


app = FastAPI(lifespan=lifespan)

# Configure CORS
origins = os.getenv("CORS_ORIGINS", "http://localhost:3000").split(",")
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
)

settings = Settings()
limiter = Limiter(key_func=get_remote_address, storage_uri=settings.rate_limit_storage_url or settings.redis_url)
app.state.limiter = limiter


@app.exception_handler(RateLimitExceeded)
async def rate_limit_handler(request: Request, exc: RateLimitExceeded):
    return JSONResponse(status_code=429, content={"detail": exc.detail})


@app.exception_handler(redis.ConnectionError)
async def redis_unavailable_handler(request: Request, exc: redis.ConnectionError):
    print(f"Cannot connect to Redis: {exc}")
    detail = "The chat service cannot reach its database. Please try again shortly."
    return JSONResponse(status_code=503, content={"detail": detail})


@app.get("/")
async def root():
    return {
        "message": "AI Digital Twin API",
        "memory_enabled": True,
        "storage": "S3" if USE_S3 else "Redis",
    }


@app.get("/health")
async def health_check():
    return {"status": "healthy", "use_s3": USE_S3}


# Every limit is shared so typed and voice messages use the same counters.
per_minute_limit = limiter.shared_limit(
    f"{settings.rate_limit_per_minute}/minute",
    scope="per_minute",
    error_message="You are sending messages too quickly. Please wait a minute.",
)
per_day_limit = limiter.shared_limit(
    f"{settings.rate_limit_per_day}/day",
    scope="per_day",
    error_message="You have reached your daily message limit. Please try again tomorrow.",
)
global_limit = limiter.shared_limit(
    f"{settings.rate_limit_global_per_day}/day",
    scope="chat_global",
    key_func=lambda: "all",
    error_message="The daily chat limit has been reached. Please try again tomorrow.",
)


def message_limits(endpoint):
    # The global limit wraps last so blocked visitors do not use it up.
    return global_limit(per_day_limit(per_minute_limit(endpoint)))


@app.post("/chat", response_model=ChatResponse)
@message_limits
async def chat(request: Request, body: ChatRequest):
    try:
        reply, session_id = run_chat(body.message, body.session_id)
        return ChatResponse(response=reply, session_id=session_id)
    except Exception as e:
        print(f"Error in chat endpoint: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/voice", response_model=VoiceResponse)
@message_limits
async def voice(request: Request, audio: UploadFile = File(...), session_id: Optional[str] = Form(None)):
    data = await audio.read(settings.max_audio_bytes + 1)
    if not data:
        raise HTTPException(status_code=422, detail="The recording is empty. Please record again.")
    if len(data) > settings.max_audio_bytes:
        raise HTTPException(status_code=413, detail="The recording is too large. Please record a shorter message.")

    try:
        transcript = Model(type="openai").transcribe((audio.filename, data, audio.content_type)).strip()
    except Exception as e:
        print(f"Error transcribing audio: {e}")
        raise HTTPException(status_code=502, detail="Your recording could not be transcribed. Please try again.")

    if not transcript:
        raise HTTPException(status_code=422, detail="No speech was heard in your recording. Please record again.")
    if len(transcript) > settings.max_message_length:
        detail = f"Your message was not sent. It is longer than {settings.max_message_length} characters."
        raise HTTPException(status_code=422, detail=detail)

    try:
        reply, session_id = run_chat(transcript, session_id)
        return VoiceResponse(response=reply, session_id=session_id, transcript=transcript)
    except Exception as e:
        print(f"Error in voice endpoint: {e}")
        raise HTTPException(status_code=500, detail="Your message was heard but a reply could not be generated.")


@app.get("/conversation/{session_id}")
async def get_conversation(session_id: str):
    """Retrieve conversation history"""
    try:
        conversation = load_conversation(session_id)
        return {"session_id": session_id, "messages": conversation}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)