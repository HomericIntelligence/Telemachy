# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- Release workflow (`.github/workflows/release.yml`) that builds
  sdist+wheel on `v*.*.*` tag pushes, cross-checks the tag against
  `pyproject.toml` and `__init__.py`, attaches artifacts to a GitHub
  Release with changelog-derived notes, and publishes to PyPI via
  Trusted Publishing. Closes #153; part of #92.
- WorkflowExecutor: declarative YAML-driven multi-agent workflow orchestration
- AgamemnonClient: async HTTP client for ProjectAgamemnon REST API
- CLI: `run`, `plan`, `validate`, `status`, `list`, `cancel` commands
- Pydantic v2 models for workflow schema validation
- Docker and local runtime support for agent provisioning

### Changed (breaking)

- `REQUIRE_TLS` env var and `AgamemnonClient.require_tls` default now `true`
  (was `false`). Closes #158.
  Telemachy will refuse to construct `AgamemnonClient` against plain `http://`
  Agamemnon URLs unless the operator explicitly sets `REQUIRE_TLS=false` or
  passes `require_tls=False` to the constructor.
  - Before: missing `REQUIRE_TLS` → silently allowed cleartext HTTP, transmitting
    the Bearer API key in the clear.
  - After: missing `REQUIRE_TLS` → `AgamemnonClient.__init__` raises
    `AgamemnonError` when `AGAMEMNON_URL` starts with `http://`. Set
    `REQUIRE_TLS=false` in your `.env` (or pass `require_tls=False`) to opt
    back in for local dev — a `WARNING` is emitted at `Settings` construction
    time.

### Removed

- NATS configuration surface: `NATS_URL` environment variable,
  `Settings.nats_url`, and the `nats_url` argument of
  `AgamemnonClient.__init__`. The surface had no implementation because
  Telemachy monitors completion by HTTP polling. NATS event monitoring
  remains tracked under #92. Part of #40. The deprecation-policy waiver is
  recorded in `docs/backwards-compat.md`; see `docs/migrations/0.2.md`.
  - Before: set `NATS_URL=nats://localhost:4222` in `.env`, read
    `settings.nats_url`, or pass `nats_url=` to `AgamemnonClient`.
  - After: remove those items. A legacy `NATS_URL` in `.env` is ignored
    with a `WARNING`; `AgamemnonClient(nats_url=...)` raises `TypeError`.
