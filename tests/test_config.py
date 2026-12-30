"""Tests for configuration settings."""

import logging
from pathlib import Path

import pytest

from telemachy.agamemnon_client import AgamemnonClient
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


def test_env_example_local_opt_in_allows_cleartext(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Verify uncommenting REQUIRE_TLS=false in the copied example opts in."""
    monkeypatch.delenv("AGAMEMNON_URL", raising=False)
    monkeypatch.delenv("REQUIRE_TLS", raising=False)
    monkeypatch.delenv("NATS_URL", raising=False)
    env_example = Path(__file__).resolve().parents[1] / ".env.example"
    example_text = env_example.read_text()
    assert "# REQUIRE_TLS=false" in example_text
    env_copy = tmp_path / ".env"
    env_copy.write_text(example_text.replace("# REQUIRE_TLS=false", "REQUIRE_TLS=false"))

    settings = Settings(_env_file=env_copy)
    assert settings.require_tls is False
    client = AgamemnonClient(**settings.client_kwargs())
    assert client is not None


def test_legacy_nats_url_in_dotenv_is_ignored_with_warning(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """A retained NATS_URL in .env must not fail Settings validation."""
    monkeypatch.delenv("NATS_URL", raising=False)
    monkeypatch.delenv("REQUIRE_TLS", raising=False)
    monkeypatch.delenv("AGAMEMNON_URL", raising=False)
    env_file = tmp_path / ".env"
    env_file.write_text("NATS_URL=nats://localhost:4222\nAGAMEMNON_URL=http://localhost:8080\n")

    with caplog.at_level(logging.WARNING, logger="telemachy.config"):
        settings = Settings(_env_file=env_file)

    assert settings.agamemnon_url == "http://localhost:8080"
    assert any("NATS_URL" in record.message for record in caplog.records)


def test_legacy_nats_url_in_environment_is_ignored_with_warning(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """A retained NATS_URL environment variable is ignored with a warning."""
    monkeypatch.setenv("NATS_URL", "nats://localhost:4222")

    with caplog.at_level(logging.WARNING, logger="telemachy.config"):
        settings = Settings(_env_file=None)

    assert settings is not None
    assert any("NATS_URL" in record.message for record in caplog.records)


def test_settings_has_no_nats_url_field(monkeypatch: pytest.MonkeyPatch) -> None:
    """Settings must not expose the removed nats_url field."""
    monkeypatch.delenv("NATS_URL", raising=False)
    settings = Settings(_env_file=None)

    assert "nats_url" not in Settings.model_fields
    assert not hasattr(settings, "nats_url")


def test_justfile_does_not_inject_agamemnon_url() -> None:
    """The justfile must not override AGAMEMNON_URL from .env with a default."""
    justfile = Path(__file__).resolve().parents[1] / "justfile"
    content = justfile.read_text()

    assert "AGAMEMNON_URL" not in content
