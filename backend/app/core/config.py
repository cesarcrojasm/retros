from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    database_url: str = ""
    app_password: str = ""
    session_secret: str = ""
    disable_auth: bool = False
    anthropic_api_key: str = ""
    anthropic_model: str = "claude-sonnet-5-5"
    supabase_url: str = ""
    supabase_service_role_key: str = ""
    supabase_storage_bucket: str = "horometer-photos"

    model_config = SettingsConfigDict(env_file=BACKEND_DIR / ".env", env_file_encoding="utf-8", extra="ignore")


def get_settings() -> Settings:
    return Settings()
