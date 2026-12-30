"""Configuration settings loaded from environment variables or .env file."""

from __future__ import annotations

import logging
import os
from pathlib import Path
from typing import Any, TypedDict

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

logger = logging.getLogger(__name__)


class AgamemnonClientKwargs(TypedDict):
    """Typed kwargs matching AgamemnonClient.__init__ parameters."""

    url: str
    api_key: str
    host_id: str
    require_tls: bool


class Settings(BaseSettings):
    """Application settings for ProjectTelemachy."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
    )

    agamemnon_url: str = "http://localhost:8080"
    agamemnon_api_key: str = ""
    workflows_dir: Path = Path("workflows")
    host_id: str = "hermes"
    require_tls: bool = True
    monitor_timeout_seconds: float = 3600.0
    monitor_max_polls: int = 7200
    log_level: str = "INFO"
    default_workflow_timeout: float = 7200.0

    @model_validator(mode="before")
    @classmethod
    def _ignore_removed_nats_url(cls, data: Any) -> Any:
        """Ignore a legacy NATS_URL entry and warn instead of raising."""
        legacy_dotenv = False
        if isinstance(data, dict):
            legacy_dotenv = "nats_url" in data or "NATS_URL" in data
            data.pop("nats_url", None)
            data.pop("NATS_URL", None)
        if legacy_dotenv or "NATS_URL" in os.environ:
            logger.warning(
                "NATS_URL is no longer supported and is ignored; Telemachy monitors "
                "task completion by HTTP polling. Remove NATS_URL from .env and the "
                "environment. See docs/migrations/0.2.md."
            )
        return data

    @model_validator(mode="after")
    def _warn_if_tls_disabled(self) -> Settings:
        if not self.require_tls:
            logger.warning(
                "REQUIRE_TLS=false set explicitly — Agamemnon traffic "
                "(including API key in Authorization header) will be "
                "transmitted in cleartext. Use only for local development."
            )
        return self

    def client_kwargs(self) -> AgamemnonClientKwargs:
        """Return keyword arguments for constructing an AgamemnonClient.

        Both ``cli.run`` and ``executor.run_workflow`` must use this so that
        client construction stays DRY and all settings are applied uniformly.
        """
        return {
            "url": self.agamemnon_url,
            "api_key": self.agamemnon_api_key,
            "host_id": self.host_id,
            "require_tls": self.require_tls,
        }


settings = Settings()
