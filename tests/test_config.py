"""Tests for configuration settings."""

import logging
from pathlib import Path

import pytest

from telemachy.agamemnon_client import AgamemnonClient, AgamemnonError
from telemachy.config import Settings


def test_require_tls_default_is_true(monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify that REQUIRE_TLS defaults to True."""
    monkeypatch.delenv("REQUIRE_TLS", raising=False)
    settings = Settings(_env_file=None)
    assert settings.require_tls is True


def test_require_tls_false_emits_warning(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """Verify that setting REQUIRE_TLS=false emits a WARNING."""
    monkeypatch.setenv("REQUIRE_TLS", "false")
    with caplog.at_level(logging.WARNING, logger="telemachy.config"):
        Settings(_env_file=None)
    assert any("cleartext" in record.message for record in caplog.records)


def test_require_tls_true_emits_no_warning(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """Verify that default REQUIRE_TLS=true emits no warning."""
    monkeypatch.delenv("REQUIRE_TLS", raising=False)
    with caplog.at_level(logging.WARNING, logger="telemachy.config"):
        Settings(_env_file=None)
    assert not any("cleartext" in record.message for record in caplog.records)


def test_client_kwargs_propagates_require_tls(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify that client_kwargs() propagates require_tls correctly."""
    # Test default (True)
    monkeypatch.delenv("REQUIRE_TLS", raising=False)
    settings = Settings(_env_file=None)
    assert settings.client_kwargs()["require_tls"] is True

    # Test override (False)
    monkeypatch.setenv("REQUIRE_TLS", "false")
    settings = Settings(_env_file=None)
    assert settings.client_kwargs()["require_tls"] is False


def test_env_example_keeps_tls_required_by_default(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify the copied .env.example does NOT weaken the TLS default.

    A user who copies the file and runs `just run` must not send the API
    key in cleartext. The copied example therefore keeps REQUIRE_TLS
    commented out (the secure default); locals opt in explicitly.
    """
    monkeypatch.delenv("AGAMEMNON_URL", raising=False)
    monkeypatch.delenv("REQUIRE_TLS", raising=False)
    env_example = Path(__file__).resolve().parents[1] / ".env.example"

    settings = Settings(_env_file=env_example)
    assert settings.require_tls is True
    with pytest.raises(AgamemnonError):
        AgamemnonClient(**settings.client_kwargs())


def test_env_example_local_opt_in_allows_cleartext(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify the documented local opt-in permits cleartext for local HTTP."""
    monkeypatch.delenv("REQUIRE_TLS", raising=False)
    env_example = Path(__file__).resolve().parents[1] / ".env.example"

    monkeypatch.setenv("REQUIRE_TLS", "false")
    settings = Settings(_env_file=env_example)
    assert settings.require_tls is False
    client = AgamemnonClient(**settings.client_kwargs())
    assert client is not None
