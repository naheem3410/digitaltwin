from pydantic_settings import BaseSettings, SettingsConfigDict
import os

# check if the .env file exists
env_path = os.path.join(os.path.dirname(__file__), "../.env")
if not os.path.isfile(env_path):
    env_path = None 

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=env_path, env_file_encoding="utf-8", extra="ignore")

    openai_api_key: str = ""
    openrouter_api_key: str = ""
    openrouter_base_url: str = ""
    ollama_base_url: str = ""

    hf_token: str = ""
    hf_base_url: str = ""

    pushover_user_key: str = ""
    pushover_app_token: str = ""
    pushover_url: str = "https://api.pushover.net/1/messages.json"

    mailgun_api_key: str = ""
    mailgun_domain: str = ""
    mailgun_from_email: str = ""
    mailgun_recipient: str = ""

    cal_username: str = ""
    cal_slot_url: str = ""
    cal_api_key: str = ""
    cal_api_version: str = ""

    rate_limit_per_minute: int = 10
    rate_limit_per_day: int = 50
    rate_limit_global_per_day: int = 500
    max_message_length: int = 2000
    max_audio_bytes: int = 2_000_000

    redis_url: str = "redis://localhost:6379"
    # Overrides where rate limit counts are kept; empty means redis_url.
    rate_limit_storage_url: str = ""
