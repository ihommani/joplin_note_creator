from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class AppConfig(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="APP_", env_file=".env", extra="ignore")

    model: str
    joplin_port: int = 41184
    joplin_token: str
    preserve_language: bool = False
    workers: int = Field(default=1, ge=1)
    patreon_cookies_browser: str | None = None
