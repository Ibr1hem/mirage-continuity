"""Enforces spec section 7 / CLAUDE.md rule 13: the domain package must
never import infrastructure or provider SDKs. Mirrors the check in
scripts/verify_repository.py but runs as part of the normal test suite."""

from __future__ import annotations

import ast
from pathlib import Path

import mirage.domain as domain_pkg

FORBIDDEN = {"fastapi", "sqlalchemy", "anthropic", "ollama", "httpx", "uvicorn"}


def _domain_module_paths() -> list[Path]:
    domain_dir = Path(domain_pkg.__file__).parent
    return list(domain_dir.rglob("*.py"))


def test_domain_package_has_modules() -> None:
    assert len(_domain_module_paths()) > 5


def test_domain_modules_never_import_forbidden_infrastructure() -> None:
    violations = []
    for path in _domain_module_paths():
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            names: list[str] = []
            if isinstance(node, ast.Import):
                names = [alias.name.split(".")[0] for alias in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module:
                names = [node.module.split(".")[0]]
            for name in names:
                if name in FORBIDDEN:
                    violations.append(f"{path.name} imports forbidden module '{name}'")

    assert violations == []
