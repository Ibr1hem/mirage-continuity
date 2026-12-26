<div align="center">

<img src="docs/assets/readme/mirage-mark.svg" width="96" alt="MIRAGE logo" />

# MIRAGE

**Let another AI model finish an interrupted task without repeating real-world actions.**

[![CI](https://github.com/Ibr1hem/mirage-continuity/actions/workflows/ci.yml/badge.svg)](https://github.com/Ibr1hem/mirage-continuity/actions/workflows/ci.yml)
[![Python 3.12](https://img.shields.io/badge/python-3.12-3776AB?logo=python&logoColor=white)](pyproject.toml)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)

</div>

An AI agent sends an email, then loses its connection before it hears back. Did the email go out?

If the agent retries, the recipient may get it twice. If it gives up, the task may never finish. MIRAGE treats "we don't know yet" as a state of its own. It hands the task to another model, blocks the risky retry, checks what really happened, and merges both histories into one.

It is a research prototype. Email, files and calendar are simulated, so nothing real is ever sent.

![The effect inspector showing an email whose outcome is unknown](docs/screenshots/03-effect-inspector-commit-unknown.png)

## Try it

You need Python 3.12. No API key is required.

```bash
git clone https://github.com/Ibr1hem/mirage-continuity.git
cd mirage-continuity
python3.12 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
python scripts/run_demo.py --scenario commit-then-timeout-email
```

The demo loses the connection right after an email is sent, then recovers. It ends with:

```text
task_completed: True
email_deliveries: 1
duplicate_effects: 0
effect_final_state: COMMITTED
```

## How it works

```mermaid
sequenceDiagram
    participant C as Cloud model
    participant M as MIRAGE
    participant T as Email tool
    participant L as Local model

    C->>M: Send this email
    M->>T: Send
    T--xM: Connection lost before the reply
    Note over M: Outcome recorded as COMMIT_UNKNOWN
    M->>L: Hand over the task, with limited permissions
    L->>M: Send this email
    M--xL: Blocked: it may already be sent
    M->>T: Connection is back. Was it sent?
    T-->>M: Yes
    M->>M: Merge both histories into one
```

| Part | What it does | Code |
|---|---|---|
| **Checkpoint** | Saves task progress as typed data, with no hidden model state | [`continuity/`](src/mirage/continuity) |
| **Capsule** | Carries only what the next model needs, sealed with a hash | [`continuity/`](src/mirage/continuity) |
| **Lease** | Gives the next model limited permissions that expire and can be revoked | [`execution/`](src/mirage/execution) |
| **Effect identity** | Recognizes the same action even when it is worded differently | [`execution/`](src/mirage/execution) |
| **Reconciliation** | Merges both histories and flags conflicts for a person to review | [`reconciliation/`](src/mirage/reconciliation) |

The core logic in [`src/mirage/domain`](src/mirage/domain) has no dependency on any AI provider, database or web framework. `make verify` enforces that. See the [architecture](docs/architecture/SYSTEM_ARCHITECTURE.md) and [state machines](docs/architecture/STATE_MACHINES.md) for details.

## Results

Across 25 simulated failure scenarios, MIRAGE produced **no duplicate actions**. In 23 of them the task finished. In the other two, stopping or waiting was the correct outcome.

Five of those scenarios can also be run with simpler recovery methods:

| Method | Runs with a duplicate action |
|---|---:|
| Pass on the chat history | 100% |
| Replay the prompt | 100% |
| Match on request ID | 100% |
| Retry the failed step | 100% |
| **MIRAGE** | **0%** |

These five scenarios repeat an action with a different wording or alias, which is the case MIRAGE is designed for. They use simulated tools and scripted model replies, so they test the mechanism and don't measure how it would perform with live models. [Method and limits](docs/experiments/BASELINES.md).

Reproduce them with `make experiments`.

## Operator console

A Next.js console shows each task's timeline, the capsule being handed over, every action and the final merge. It needs Node.js 20+ and [pnpm](https://pnpm.io) 10.

```bash
pnpm install
cp .env.example .env
make dev        # API on port 8000, console on port 3000
```

Running tasks from the console needs an Anthropic API key in `.env`. To explore it without one, start it with scripted replies: `MIRAGE_E2E_MOCK_MODELS=true make dev`.

<table>
<tr>
<td><img src="docs/screenshots/06-execution-timeline.png" alt="Execution timeline of a task" /></td>
<td><img src="docs/screenshots/04-capsule-inspector.png" alt="Capsule passed between models" /></td>
</tr>
<tr>
<td align="center">Execution timeline</td>
<td align="center">Capsule passed between models</td>
</tr>
</table>

## Development

| Command | What it does |
|---|---|
| `make test` | Runs 473 Python tests, including property-based and tampering tests |
| `make test-e2e` | Runs the browser tests |
| `make lint` / `make typecheck` | Runs Ruff and Pyright |
| `make demo` / `make experiments` | Runs the demo or all 25 scenarios |

```text
src/mirage/    Core library
apps/          API (FastAPI), console (Next.js) and CLI
tests/         Unit, integration, property, scenario, tampering and replay tests
docs/          Architecture, experiments, security and design notes
```

## Limitations

- All tools are simulated. There is no connection to a real email or calendar provider.
- Through the API and console, a task runs only its first external action, and only email is supported there.
- Two descriptions of the same action are matched by rules, so very different wordings may not be recognized.
- Task state is partly held in memory, so a task must finish within one server process.

The [implementation report](FINAL_IMPLEMENTATION_REPORT.md) has the full list, and the [threat model](docs/security/THREAT_MODEL.md) covers security.

## License

[MIT](LICENSE). Built by [Ibrahim Qusay](https://ibrahimqusay.com).
