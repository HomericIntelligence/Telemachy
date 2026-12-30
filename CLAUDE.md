# ProjectTelemachy — CLAUDE.md

## Project Overview

ProjectTelemachy is a declarative workflow engine that automates multi-agent workflows by calling the
ProjectAgamemnon REST API. Users define workflows in YAML; Telemachy parses them, provisions agents and
teams via Agamemnon, assigns tasks with dependency ordering, monitors execution by polling
Agamemnon's REST API (NATS-based event monitoring is planned — see issue #92), and
tears down resources according to the workflow's teardown policy.

**This project uses ProjectAgamemnon exclusively as its execution backend.**
There is no parallel agent system — all agent lifecycle management flows through Agamemnon's REST API.

## Architecture

```
Workflow YAML
    │
    ▼
WorkflowSpec (Pydantic)
    │
    ▼
WorkflowExecutor
    ├── AgamemnonClient  →  POST /v1/agents              (create agents)
    ├── AgamemnonClient  →  POST /v1/agents/{id}/start   (start agents)
    ├── AgamemnonClient  →  POST /v1/teams               (create teams)
    ├── AgamemnonClient  →  POST /v1/teams/{id}/tasks    (create tasks)
    ├── AgamemnonClient  →  GET /v1/teams/{id}/tasks     (HTTP polling, current path)
    ├── NATS subscriber  →  monitor task completion events (future option, issue #92)
    └── AgamemnonClient  →  DELETE /v1/agents/{id}       (teardown)
```

### Key Components

- `telemachy/models.py` — Pydantic models for the workflow schema (AgentSpec, TaskSpec, TeamSpec, WorkflowSpec, WorkflowState)
- `telemachy/agamemnon_client.py` — Async HTTP client wrapping all ProjectAgamemnon REST endpoints used
- `telemachy/executor.py` — Orchestrates the full workflow lifecycle: provision → assign tasks → monitor → teardown
- `telemachy/cli.py` — Typer CLI (`run`, `plan`, `status`, `validate`, `list`, `cancel`)
- `telemachy/config.py` — Settings loaded from environment / `.env`

## Workflow Schema

```yaml
apiVersion: telemachy/v1
metadata:
  name: string
  description: string
agents:
  - name: string
    program: string          # default: claude-code
    model: string | null
    working_dir: string      # default: /tmp
    runtime: local | docker  # default: local
    docker_image: string | null
    cpus: int                # default: 2
    memory: string           # default: 4g
teams:
  - name: string
    agents: [string]         # references to agent names
    tasks:
      - subject: string
        description: string
        assign_to: string    # agent name
        blocked_by: [string] # task subjects
teardown: on_completion | on_failure | never
```

## Key Principles

1. **Declarative** — workflows describe desired state; Telemachy handles how to get there.
2. **Agamemnon exclusive** — never spawn agents directly; always call ProjectAgamemnon's REST API.
3. **Idempotent teardown** — teardown is always safe to re-run; errors are logged but do not block.
4. **Dependency-respecting** — tasks with `blocked_by` are not submitted until their predecessors complete.
5. **Observable** — all state transitions are logged; completion is currently detected by HTTP
   polling against Agamemnon (NATS event-driven completion is planned).
6. **Type-safe** — all Python code uses type hints; Pydantic validates all external data.

## Repository Structure

```
ProjectTelemachy/
├── src/
│   └── telemachy/
│       ├── __init__.py           # version
│       ├── cli.py                # Typer CLI entry point
│       ├── config.py             # Settings / env vars
│       ├── executor.py           # WorkflowExecutor
│       ├── agamemnon_client.py   # ProjectAgamemnon REST client
│       └── models.py             # Pydantic workflow models
├── workflows/
│   ├── example.yaml              # Simple 2-agent example
│   └── fleet-deploy.yaml         # Docker fleet example
├── tests/
│   ├── __init__.py
│   ├── test_models.py
│   └── test_executor.py
├── .env.example
├── CLAUDE.md
├── README.md
├── justfile
└── pixi.toml
```

## Development Guidelines

- All Python files must have type hints on all functions and class attributes.
- Use `async`/`await` throughout for I/O operations (HTTP today; future NATS work is tracked under #92).
- Use `httpx.AsyncClient` for all HTTP calls; never `requests`.
- Pydantic v2 models for all structured data.
- Errors from Agamemnon should raise typed exceptions, not generic ones.
- Tests use `pytest-asyncio` and mock the `AgamemnonClient` at the boundary.
- CI enforces a minimum coverage of **75%** via `--cov-fail-under=75` on
  the `Test (pytest)` step in `.github/workflows/ci.yml`. Measured
  baseline at the time of the gate's introduction was 78%. Raise the
  floor in a follow-up PR once coverage rises and stabilises.

## Agent Guardrails

AI agents (Claude, Myrmidon swarm, automation) working in this repository must
obey the following hard rules. These guardrails apply on top of the rest of
this document, the project's `CONTRIBUTING.md`, and the user's per-machine
memory.

- **Never commit directly to `main`.** All changes flow through pull requests.
- **Never `--admin` merge.** Squash-merge through GitHub UI or `gh pr merge --auto --squash` only.
- **Never delete branches with `git branch -d/-D`.** Use a different branch name instead.
- **Never delete a running agent or team via Agamemnon.** Always follow the
  workflow's declared `teardown` policy (`on_completion`, `on_failure`,
  `never`) — never short-circuit it from an agent shell.
- **Always `just plan` before `just run`** on a workflow you didn't author.
- **Always `just validate` before opening a PR** that touches a workflow YAML.
- **Never bypass `pre-commit`** unless the brief explicitly authorises
  `--no-verify` (it stalls on cold worktrees; document the bypass in the
  PR body).
- **Never write to `pixi.lock` by hand;** regenerate via `pixi install`.
- **Always re-run the license audit when adding or major-bumping a
  runtime dependency.** Update `docs/license-audit.md` in the same
  PR; re-run `pixi run license-audit` to print the current declared
  set for cross-checking.
- **Workflow YAML is a public API** — any change to required fields,
  default values, or schema constraints requires a `MINOR` (additive) or
  `MAJOR` (breaking) version bump per `docs/backwards-compat.md`.

If a task appears to require violating one of the rules above, stop and
open an issue describing the conflict before proceeding.

## Common Commands

```bash
just run workflows/example.yaml    # execute a workflow
just plan workflows/example.yaml   # dry-run: print what would be created
just validate workflows/example.yaml  # validate YAML schema only
just test                          # run pytest
just lint                          # ruff check
just format                        # ruff format
```

## Planned Features

`status`, `list`, and `cancel` commands are not yet implemented. They
require a persistent workflow-state backend (no design selected yet —
not covered by #92, which scopes NATS event ingestion only). Until a
state backend lands, query ProjectAgamemnon directly for live agent and
team status.

## Environment Variables

| Variable | Default | Description |
| --- | --- | --- |
| `AGAMEMNON_URL` | `http://localhost:8080` | ProjectAgamemnon base URL |
| `AGAMEMNON_API_KEY` | `` | API key (if auth enabled) |
| `NATS_URL` | `nats://localhost:4222` | Deprecated and ignored. Removal is planned for 0.3.0. NATS monitoring is tracked under issue #92. |
| `WORKFLOWS_DIR` | `workflows` | Directory to search for workflow YAML files |
| `HOST_ID` | `hermes` | Host identifier embedded in Agamemnon task assignments |
| `REQUIRE_TLS` | `true` | Reject non-TLS Agamemnon connections when `true` |
| `LOG_LEVEL` | `INFO` | Python logging level (DEBUG, INFO, WARNING, ERROR) |
| `MONITOR_TIMEOUT_SECONDS` | `3600` | Seconds before workflow monitor times out |
| `MONITOR_MAX_POLLS` | `7200` | Maximum polling attempts for workflow monitor |
| `DEFAULT_WORKFLOW_TIMEOUT` | `7200` | Per-workflow execution timeout in seconds |

<!-- triage: 2026-04-24 myrmidon-swarm implementation pass complete -->
<!-- 17 PRs merged, all remaining issues tracked individually -->
