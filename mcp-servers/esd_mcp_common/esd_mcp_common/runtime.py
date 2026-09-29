"""Constrained filesystem access and append-only, per-call provenance."""
from __future__ import annotations

import functools
import hashlib
import inspect
import json
import os
import subprocess
import time
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from mcp.server.mcpserver import MCPServer as SDKServer


def workspace_path(workspace: str) -> Path:
    root = Path(workspace).resolve(strict=True)
    if not root.is_dir():
        raise ValueError("Workspace must be an existing directory")
    allowed = os.environ.get("ESD_WORKSPACE_ROOT")
    if allowed and not root.is_relative_to(Path(allowed).resolve(strict=True)):
        raise ValueError("Workspace is outside the configured workspace root")
    return root


def contained_path(root: Path, value: str | Path, *, must_exist: bool = False) -> Path:
    candidate = Path(value)
    if "\x00" in str(value):
        raise ValueError("NUL in path")
    candidate = (candidate if candidate.is_absolute() else root / candidate).resolve()
    if not candidate.is_relative_to(root.resolve()):
        raise ValueError("Path escapes the workspace")
    if must_exist and not candidate.exists():
        raise ValueError(f"Required path does not exist: {value}")
    return candidate


def write_evidence(root: Path, name: str, data: Any) -> Path:
    path = contained_path(root, Path("evidence") / name)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + "." + uuid.uuid4().hex + ".tmp")
    temp.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    os.replace(temp, path)
    return path


def tool_version(name: str) -> str:
    try:
        result = subprocess.run([name, "--version"], capture_output=True, text=True, timeout=10)
        lines = (result.stdout or result.stderr).strip().splitlines()
        return lines[0][:200] if result.returncode == 0 and lines else "unavailable"
    except (OSError, subprocess.SubprocessError):
        return "unavailable"


def source_hash(root: Path) -> str:
    digest = hashlib.sha256()
    for directory in ("src", "needs", "tests"):
        for path in sorted((root / directory).rglob("*")):
            if path.is_file():
                contained_path(root, path, must_exist=True)
                if "__pycache__" not in path.parts:
                    digest.update(path.relative_to(root).as_posix().encode())
                    digest.update(path.read_bytes())
    return digest.hexdigest()


def provenance(root: Path, tool: str, inputs: dict[str, Any], status: str, evidence: str) -> dict:
    try:
        proc = subprocess.run(["git", "rev-parse", "HEAD"], cwd=root, capture_output=True, text=True, timeout=5)
        commit = proc.stdout.strip() if proc.returncode == 0 else "unversioned"
    except (OSError, subprocess.SubprocessError):
        commit = "unavailable"
    # Context is supplied by the trusted host. Unknown model identity is never invented.
    record = {
        "recordId": str(uuid.uuid4()), "timestamp": datetime.now(UTC).isoformat(),
        "user": os.environ.get("ESD_USER", os.environ.get("USERNAME", "unknown")),
        "agent": os.environ.get("ESD_AGENT", "reviewer"),
        "model": os.environ.get("ESD_MODEL", "none-deterministic-tool"),
        "modelVersion": os.environ.get("ESD_MODEL_VERSION", "not-applicable"),
        "promptId": os.environ.get("ESD_PROMPT_ID", "direct-tool-call"),
        "skillVersions": {}, "tool": tool, "toolVersion": "0.1.0",
        "inputHash": hashlib.sha256(json.dumps(inputs, sort_keys=True).encode()).hexdigest(),
        "resultStatus": status if status in {"pass", "fail", "error", "pending", "skipped"} else "pass",
        "evidencePath": evidence, "commitSha": commit, "reviewer": None, "decision": None,
    }
    path = contained_path(root, "evidence/provenance.jsonl")
    path.parent.mkdir(parents=True, exist_ok=True)
    # O_APPEND prevents concurrent processes from overwriting an existing record.
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
    try:
        os.write(descriptor, (json.dumps(record, ensure_ascii=False) + "\n").encode("utf-8"))
    finally:
        os.close(descriptor)
    return record


class MCPServer(SDKServer):
    """Every registered workspace tool emits evidence and provenance, including failures."""

    def tool(self, *args: Any, **kwargs: Any):
        register = super().tool(*args, **kwargs)

        def decorate(function):
            @functools.wraps(function)
            async def audited(*call_args, **call_kwargs):
                inputs = inspect.signature(function).bind(*call_args, **call_kwargs)
                inputs.apply_defaults()
                parameters = dict(inputs.arguments)
                started = time.monotonic()
                root = None
                try:
                    if "workspace" in parameters:
                        root = workspace_path(parameters["workspace"])
                    response = await function(*call_args, **call_kwargs)
                    parsed = json.loads(response)
                except (OSError, ValueError, TypeError, subprocess.SubprocessError) as exc:
                    parsed = {"status": "error", "summary": str(exc), "details": type(exc).__name__}
                if isinstance(parsed, dict) and ("status" in parsed or "needs" in parsed):
                    parsed.setdefault("duration_ms", int((time.monotonic() - started) * 1000))
                if root is not None:
                    try:
                        evidence = write_evidence(root, f"tool-{function.__name__}-{uuid.uuid4().hex}.json", parsed)
                        provenance(root, f"{self.name}:{function.__name__}", parameters,
                                   parsed.get("status", "pass") if isinstance(parsed, dict) else "pass",
                                   evidence.relative_to(root).as_posix())
                    except (OSError, ValueError) as exc:
                        return json.dumps({"status": "error", "summary": f"Cannot persist required evidence: {exc}"})
                return json.dumps(parsed, ensure_ascii=False)

            register(audited)
            return audited

        return decorate
