#!/usr/bin/env python
"""Repository verification script (spec section 49, Phase 00).

Checks structural and architectural invariants that should hold at every
point in the build, independent of which phase is currently in progress:

- Required top-level files exist.
- `.env` is not tracked by git.
- Required directory structure exists.
- The domain layer (`src/mirage/domain`) never imports infrastructure or
  provider SDKs (FastAPI, SQLAlchemy, Anthropic, Ollama, frontend code).

Exits non-zero and prints every failure if any check fails.
"""

from __future__ import annotations

import ast
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

REQUIRED_FILES = [
    "CLAUDE.md",
    "README.md",
    "LICENSE",
    "SECURITY.md",
    "CONTRIBUTING.md",
    "Makefile",
    "pyproject.toml",
    "package.json",
    "pnpm-workspace.yaml",
    ".env.example",
]

REQUIRED_DIRS = [
    "apps/api/src/mirage_api",
    "apps/web/app",
    "apps/cli/src/mirage_cli",
    "src/mirage/domain",
    "src/mirage/application",
    "src/mirage/ports",
    "src/mirage/models",
    "src/mirage/continuity",
    "src/mirage/execution",
    "src/mirage/reconciliation",
    "src/mirage/simulation",
    "src/mirage/tools",
    "src/mirage/storage",
    "src/mirage/observability",
    "src/mirage/security",
    "tests/unit",
    "tests/integration",
    "tests/property",
    "tests/scenarios",
    "tests/adversarial",
    "tests/replay",
    "tests/api",
    "docs/invention",
    "docs/architecture/ADR",
    "docs/implementation",
    "docs/experiments",
    "docs/security",
    "fixtures/documents",
    "artifacts",
    "scripts",
]

FORBIDDEN_DOMAIN_IMPORTS = {
    "fastapi",
    "sqlalchemy",
    "anthropic",
    "ollama",
    "httpx",
    "uvicorn",
}


def check_required_files() -> list[str]:
    failures = []
    for rel in REQUIRED_FILES:
        if not (ROOT / rel).is_file():
            failures.append(f"missing required file: {rel}")
    return failures


def check_required_dirs() -> list[str]:
    failures = []
    for rel in REQUIRED_DIRS:
        if not (ROOT / rel).is_dir():
            failures.append(f"missing required directory: {rel}")
    return failures


def check_env_not_tracked() -> list[str]:
    result = subprocess.run(
        ["git", "ls-files", ".env"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    if result.stdout.strip():
        return [".env is tracked by git — must never be committed"]
    return []


def check_domain_purity() -> list[str]:
    failures = []
    domain_dir = ROOT / "src" / "mirage" / "domain"
    if not domain_dir.is_dir():
        return failures

    for path in domain_dir.rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            module_names: list[str] = []
            if isinstance(node, ast.Import):
                module_names = [alias.name.split(".")[0] for alias in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module:
                module_names = [node.module.split(".")[0]]

            for name in module_names:
                if name in FORBIDDEN_DOMAIN_IMPORTS:
                    rel = path.relative_to(ROOT)
                    failures.append(
                        f"domain purity violation: {rel} imports forbidden module '{name}'"
                    )
    return failures


def main() -> int:
    all_failures: list[str] = []
    all_failures += check_required_files()
    all_failures += check_required_dirs()
    all_failures += check_env_not_tracked()
    all_failures += check_domain_purity()

    if all_failures:
        print(f"Repository verification FAILED ({len(all_failures)} issue(s)):\n")
        for failure in all_failures:
            print(f"  - {failure}")
        return 1

    print("Repository verification passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
