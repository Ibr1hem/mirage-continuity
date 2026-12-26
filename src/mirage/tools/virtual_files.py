"""Virtual file system provider (spec section 25.2).

Two tools share this module because they play distinct roles in spec
section 13's `required_tools` vocabulary (`virtual_file.read`,
`virtual_file.write`): reads serve fixture documents under
`fixtures/documents/` (never written to), writes go to an in-memory
generated-file store with per-path version tracking (create = version 1,
update = version N+1), used for "Simulate version conflict" and
"Simulate write-after-commit timeout."
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from pydantic import BaseModel

from mirage.domain.enums import EffectAttemptStatus, FailureMode
from mirage.ports.tools import ToolResult
from mirage.security.integrity import content_hash

DEFAULT_FIXTURES_DIR = Path(__file__).resolve().parents[3] / "fixtures" / "documents"


class FileReadTarget(BaseModel):
    path: str


class VirtualFileReadTool:
    name = "virtual_file.read"

    def __init__(self, fixtures_dir: Path = DEFAULT_FIXTURES_DIR) -> None:
        self._fixtures_dir = fixtures_dir.resolve()

    def invoke(
        self,
        target: dict[str, Any],
        payload: dict[str, Any],
        idempotency_key: str,
        failure_mode: FailureMode = FailureMode.NONE,
    ) -> ToolResult:
        read_target = FileReadTarget.model_validate(target)
        requested = (self._fixtures_dir / read_target.path).resolve()
        if not requested.is_relative_to(self._fixtures_dir):
            return ToolResult(outcome=EffectAttemptStatus.FAILED, error_code="PATH_TRAVERSAL_REJECTED")
        if not requested.is_file():
            return ToolResult(outcome=EffectAttemptStatus.FAILED, error_code="NOT_FOUND")

        content = requested.read_text(encoding="utf-8")
        digest = content_hash(content)
        return ToolResult(
            outcome=EffectAttemptStatus.SUCCEEDED,
            provider_reference=read_target.path,
            receipt_payload={"path": read_target.path, "content": content, "content_hash": digest},
        )

    def query(self, idempotency_key: str) -> ToolResult | None:
        return None


class FileWriteTarget(BaseModel):
    path: str


class FileWritePayload(BaseModel):
    content: str
    expected_version: int | None = None


@dataclass
class _StoredFile:
    content: str
    version: int
    content_hash: str


class VirtualFileWriteTool:
    name = "virtual_file.write"

    def __init__(self) -> None:
        self._files: dict[str, _StoredFile] = {}
        self._provider_records: dict[str, ToolResult] = {}

    def invoke(
        self,
        target: dict[str, Any],
        payload: dict[str, Any],
        idempotency_key: str,
        failure_mode: FailureMode = FailureMode.NONE,
    ) -> ToolResult:
        if idempotency_key in self._provider_records:
            return self._provider_records[idempotency_key]

        write_target = FileWriteTarget.model_validate(target)
        write_payload = FileWritePayload.model_validate(payload)

        current = self._files.get(write_target.path)
        current_version = current.version if current else 0

        if (
            write_payload.expected_version is not None
            and write_payload.expected_version != current_version
        ):
            # Version conflict is not committed - nothing stored as an
            # authoritative record (there is nothing new to query).
            return ToolResult(outcome=EffectAttemptStatus.FAILED, error_code="VERSION_CONFLICT")

        if failure_mode == FailureMode.FAIL_BEFORE_COMMIT:
            return ToolResult(outcome=EffectAttemptStatus.FAILED, error_code="FAIL_BEFORE_COMMIT")

        new_version = current_version + 1
        digest = content_hash(write_payload.content)
        self._files[write_target.path] = _StoredFile(
            content=write_payload.content, version=new_version, content_hash=digest
        )
        provider_reference = f"{write_target.path}@v{new_version}"
        receipt_payload = {
            "path": write_target.path,
            "version": new_version,
            "content_hash": digest,
        }
        authoritative = ToolResult(
            outcome=EffectAttemptStatus.SUCCEEDED,
            provider_reference=provider_reference,
            receipt_payload=receipt_payload,
        )
        self._provider_records[idempotency_key] = authoritative

        if failure_mode == FailureMode.COMMIT_THEN_TIMEOUT:
            return ToolResult(
                outcome=EffectAttemptStatus.COMMIT_UNKNOWN, provider_reference=provider_reference
            )

        return authoritative

    def query(self, idempotency_key: str) -> ToolResult | None:
        return self._provider_records.get(idempotency_key)

    def read_generated(self, path: str) -> _StoredFile | None:
        return self._files.get(path)
