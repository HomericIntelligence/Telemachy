"""Configuration settings loaded from environment variables or .env file."""

from __future__ import annotations

import logging
import warnings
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
    nats_url: str


class Settings(BaseSettings):
    """Application settings for ProjectTelemachy."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
    )

    agamemnon_url: str = "http://localhost:8080"
    agamemnon_api_key: str = ""
    nats_url: str = "nats://localhost:4222"
    workflows_dir: Path = Path("workflows")
    host_id: str = "hermes"
    require_tls: bool = True
    monitor_timeout_seconds: float = 3600.0
    monitor_max_polls: int = 7200
    log_level: str = "INFO"
    default_workflow_timeout: float = 7200.0

    def __getattribute__(self, name: str) -> Any:
        if name == "nats_url":
            warnings.warn(
                "Settings.nats_url is deprecated and ignored; Telemachy "
                "monitors task completion by HTTP polling. NATS monitoring "
                "is tracked under issue #92. Removal is planned for 0.3.0.",
                DeprecationWarning,
                stacklevel=2,
            )
        return super().__getattribute__(name)

    @model_validator(mode="after")
    def _warn_if_tls_disabled(self) -> Settings:
        if not self.require_tls:
            logger.warning(
                "REQUIRE_TLS=false set explicitly — Agamemnon traffic "
                "(including API key in Authorization header) will be "
                "transmitted in cleartext. Use only for local development."
            )
        if "nats_url" in self.model_fields_set:
            logger.warning(
                "NATS_URL is deprecated and ignored; Telemachy monitors task "
                "completion by HTTP polling. NATS monitoring is tracked under "
                "issue #92. Removal is planned for 0.3.0."
            )
        return self

    def client_kwargs(self) -> AgamemnonClientKwargs:
        """Return keyword arguments for constructing an AgamemnonClient.

        Both ``cli.run`` and ``executor.run_workflow`` must use this so that
        client construction stays DRY and all settings are applied uniformly.
        """
        nats_url = self.__dict__["nats_url"] if "nats_url" in self.model_fields_set else ""
        return {
            "url": self.agamemnon_url,
            "api_key": self.agamemnon_api_key,
            "host_id": self.host_id,
            "require_tls": self.require_tls,
            "nats_url": nats_url,
        }


settings = Settings()
