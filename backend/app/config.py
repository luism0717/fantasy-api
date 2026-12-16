from typing import Annotated

from pydantic import field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Settings(BaseSettings):
    """All app configuration. Read from environment variables or a .env file.

    Required fields have no default, so the app fails at startup if they are missing.
    """

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str
    secret_key: str
    # Only needed by the test suite; it must point at a separate database.
    test_database_url: str | None = None

    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60 * 24  # 1 day
    # Set COOKIE_SECURE=false only for plain-http local setups that are not localhost (Safari).
    cookie_secure: bool = True

    log_level: str = "INFO"
    log_json: bool = True  # set LOG_JSON=false for human-readable logs in local dev

    # Comma-separated in the environment, e.g. "http://localhost:5173,https://app.example.com"
    cors_origins: Annotated[list[str], NoDecode]

    @field_validator("cors_origins", mode="before")
    @classmethod
    def split_origins(cls, v):
        if isinstance(v, str):
            return [o.strip() for o in v.split(",") if o.strip()]
        return v

    @field_validator("secret_key", "database_url")
    @classmethod
    def not_blank(cls, v):
        if not v.strip():
            raise ValueError("must not be empty")
        return v


settings = Settings()  # type: ignore[call-arg]  # fields come from env vars
