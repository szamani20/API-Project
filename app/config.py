"""Application settings merged from config/config.yaml and .env."""
from functools import lru_cache
from pathlib import Path

from pydantic import BaseModel
from pydantic_settings import (
    BaseSettings,
    PydanticBaseSettingsSource,
    SettingsConfigDict,
    YamlConfigSettingsSource,
)

_ROOT = Path(__file__).resolve().parents[1]
_CONFIG_PATH = _ROOT / "config" / "config.yaml"
_ENV_PATH = _ROOT / ".env"


class APIConfig(BaseModel):
    host: str
    port: int


class DatabaseConfig(BaseModel):
    path: str


class GitHubConfig(BaseModel):
    base_url: str
    freshness_ttl_seconds: int
    per_page: int
    max_pages: int


class OpenAIConfig(BaseModel):
    summary_model: str
    tool_call_model: str
    summary_system_prompt_path: str
    tool_call_system_prompt_path: str


class Settings(BaseSettings):
    """Top-level settings; nested groups come from YAML, secrets from .env."""

    model_config = SettingsConfigDict(
        yaml_file=str(_CONFIG_PATH),
        env_file=str(_ENV_PATH),
        extra="ignore",
    )

    api: APIConfig
    database: DatabaseConfig
    github: GitHubConfig
    openai: OpenAIConfig

    github_api_key: str | None = None
    openai_api_key: str

    @classmethod
    def settings_customise_sources(
        cls,
        settings_cls: type[BaseSettings],
        init_settings: PydanticBaseSettingsSource,
        env_settings: PydanticBaseSettingsSource,
        dotenv_settings: PydanticBaseSettingsSource,
        file_secret_settings: PydanticBaseSettingsSource,
    ) -> tuple[PydanticBaseSettingsSource, ...]:
        """Register the YAML file as an additional settings source."""
        return (
            init_settings,
            env_settings,
            dotenv_settings,
            YamlConfigSettingsSource(settings_cls),
            file_secret_settings,
        )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return a process-wide cached Settings instance."""
    return Settings()