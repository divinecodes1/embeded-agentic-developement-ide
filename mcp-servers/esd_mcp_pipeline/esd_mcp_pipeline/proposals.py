"""Prepare reviewable changes in isolation. This module never approves or applies them."""
from __future__ import annotations

import difflib
import hashlib
import json
import os
import re
import shutil
import subprocess
import uuid
from pathlib import Path

from esd_mcp_common import contained_path, workspace_path
from esd_mcp_common.needs import parse_rst
from esd_mcp_common.runtime import provenance, source_hash

PHASE_PATHS = {
    "code": ("src/",), "unittest": ("tests/unit/",),
    "swrq": ("needs/software_requirements.rst",), "swa": ("needs/architecture.rst",),
    "design": ("needs/design.rst", "src/"),
    "itest": ("tests/integration/", "needs/integration_tests.rst"),
    "qtest": ("tests/qualification/", "needs/qualification_tests.rst"),
}

# esd_mcp_sim executes the scripts under tests/integration/scenarios/, so a model
# that could write one would gain arbitrary code execution on the gate runner.
# The .c/.h/.rst suffix whitelist below already excludes .sh, but the scenario
# directory is refused by name as well so the guarantee does not depend on a
# future suffix being added to that set.
FORBIDDEN_DIRS = ("tests/integration/scenarios/", "src/hal/include/")


def _allowed(phase: str, name: str) -> bool:
    if name.startswith(("/", "\\")) or "\\" in name or ":" in name or ".." in name.split("/"):
        return False
    if not any(name.startswith(p) if p.endswith("/") else name == p for p in PHASE_PATHS.get(phase, ())):
        return False
    if name.startswith(FORBIDDEN_DIRS):
        return False
    if phase == "design" and name.startswith("src/") and not name.endswith(".h"):
        return False
    return Path(name).suffix in {".c", ".h", ".rst"}


def _immutable_approvals(original: Path, candidate: Path) -> None:
    before, errors = parse_rst(original) if original.exists() else ([], [])
    after, issues = parse_rst(candidate)
    if errors or issues:
        raise ValueError("Invalid requirement syntax: "+"; ".join(errors+issues))
    old = {n["id"]: n for n in before}
    new = {n["id"]: n for n in after}
    if len(new) != len(after):
        raise ValueError("Proposal contains duplicate artifact IDs")
    for iid, item in old.items():
        if item["status"] == "approved":
            def stable(n: dict) -> dict:
                return {k: v for k, v in n.items() if k not in {"file", "line"}}
            if iid not in new or stable(item) != stable(new[iid]):
                raise ValueError(f"Approved artifact {iid} may not be changed by an agent")
    for iid, item in new.items():
        if item["status"] == "approved" and (iid not in old or old[iid]["status"] != "approved"):
            raise ValueError("A proposal may not manufacture an approval")


def stage_proposal(workspace: str, phase: str, changes: list[dict], model: str, model_version: str,
                   prompt_id: str, expected_source_hash: str) -> dict:
    root = workspace_path(workspace)
    if phase not in PHASE_PATHS or not 1 <= len(changes) <= 20:
        raise ValueError("Invalid proposal phase or number of files")
    if source_hash(root) != expected_source_hash:
        raise ValueError("Workspace changed since context was collected; regenerate the proposal")
    names = []
    for change in changes:
        if set(change) != {"path", "content"} or not isinstance(change["content"], str):
            raise ValueError("Changes must contain only path and content strings")
        name = change["path"]
        if not isinstance(name, str) or not _allowed(phase, name):
            raise ValueError(f"Phase {phase} may not modify {name}")
        if name in names:
            raise ValueError("Proposal repeats a file")
        names.append(name)
        contained_path(root, name)
    if sum(len(c["content"].encode()) for c in changes) > 512000:
        raise ValueError("Proposal exceeds the 512 KB limit")
    identifier = uuid.uuid4().hex
    base = contained_path(root, "evidence/proposals/"+identifier)
    snapshot = base/"workspace"
    # Refuse links entirely: a copy must not import files outside the trusted workspace.
    def ignore(directory, entries):
        excluded = {".git", ".venv", "venv", "node_modules", "build", "dist", "evidence", "__pycache__", ".env"}
        return [e for e in entries if e in excluded or e.startswith(".env.") or Path(directory, e).is_symlink()]
    shutil.copytree(root, snapshot, ignore=ignore)
    diffs = []
    files = []
    for change in changes:
        name, text = change["path"], change["content"]
        original = contained_path(root, name)
        target = contained_path(snapshot, name)
        before = original.read_text(encoding="utf-8") if original.exists() else ""
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
        if target.suffix == ".rst":
            _immutable_approvals(original, target)
        diffs.extend(difflib.unified_diff(before.splitlines(keepends=True), text.splitlines(keepends=True),
                                          fromfile="a/"+name, tofile="b/"+name))
        files.append({"path": name, "beforeHash": hashlib.sha256(original.read_bytes()).hexdigest() if original.exists() else None,
                      "afterHash": hashlib.sha256(target.read_bytes()).hexdigest(), "content": text})
    (base/"changes.patch").write_text("".join(diffs), encoding="utf-8")
    report = {"id": identifier, "status": "pending", "summary": f"{len(files)} files staged for verification",
              "phase": phase, "sourceHash": expected_source_hash, "files": files,
              "model": model, "modelVersion": model_version, "promptId": prompt_id,
              "workspace": str(snapshot), "patchPath": str(base/"changes.patch"),
              "reviewer": None, "decision": None}
    (base/"proposal.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    provenance(root, "esd-mcp-pipeline:stage_proposal", {"phase": phase, "files": names, "sourceHash": expected_source_hash,
               "model": model, "modelVersion": model_version, "promptId": prompt_id}, "pending",
               (base/"proposal.json").relative_to(root).as_posix())
    return report


def _mount_source(path: Path) -> str:
    """Host path for a bind mount, which the daemon — not this process — resolves.

    When the gateway itself runs in a container (docker-compose.proposals.yml),
    the staged workspace is visible here under ESD_WORKSPACE_ROOT but the daemon
    only knows the host path given by ESD_HOST_WORKSPACE. Unset: paths already
    are host paths and are used unchanged.
    """
    host_root = os.environ.get("ESD_HOST_WORKSPACE")
    container_root = os.environ.get("ESD_WORKSPACE_ROOT")
    if not host_root or not container_root:
        return str(path)
    root = Path(container_root).resolve()
    if not path.resolve().is_relative_to(root):
        raise ValueError("Staged workspace is outside the configured workspace root")
    relative = path.resolve().relative_to(root).as_posix()
    return host_root.rstrip("/\\") + ("/" + relative if relative else "")


def verify_proposal(workspace: str, proposal_id: str) -> dict:
    root = workspace_path(workspace)
    if not re.fullmatch(r"[a-f0-9]{32}", proposal_id):
        raise ValueError("Invalid proposal identifier")
    base = contained_path(root, "evidence/proposals/"+proposal_id, must_exist=True)
    report = json.loads((base/"proposal.json").read_text(encoding="utf-8"))
    if source_hash(root) != report["sourceHash"]:
        return {"status": "fail", "summary": "Workspace changed; proposal must be regenerated"}
    if not shutil.which("docker"):
        return {"status": "error", "summary": "Docker required to verify generated code in an isolated toolchain"}
    image = os.environ.get("ESD_TOOLCHAIN_IMAGE", "esd-ai-toolchain:0.1.0")
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._/:@-]*", image):
        raise ValueError("Invalid toolchain image name")
    phase = report["phase"]
    # itest builds under the host-test preset and must keep traceability intact;
    # qtest contributes QT_ need items only, so trace is the gate that can judge
    # it. Neither runs G6/HIL here: those need a scenario or real hardware, which
    # a sandboxed --network none container does not have.
    gates = {"code": ["G1", "G2"], "unittest": ["G1", "G3", "G4"],
             "swrq": ["G7"], "swa": ["G7"], "design": ["G5", "G7"],
             "itest": ["G1", "G7"], "qtest": ["G7"]}[phase]
    command = ["docker", "run", "--rm", "--network", "none", "--cap-drop", "ALL",
               "--security-opt", "no-new-privileges", "--read-only", "--pids-limit", "256",
               "--memory", "2g", "--cpus", "2", "--tmpfs", "/tmp:rw,noexec,nosuid,size=256m",
               "--mount", f"type=bind,source={_mount_source(base/'workspace')},target=/workspace", "--workdir", "/workspace",
               image, "esd-pipeline", "run", "--workspace", "/workspace", "--profile", "M3", "--gates", *gates]
    proc = subprocess.run(command, capture_output=True, text=True, timeout=1800)
    evidence = base/"workspace/evidence/pipeline-latest.json"
    result = json.loads(evidence.read_text(encoding="utf-8")) if evidence.exists() else {}
    results = result.get("gates", {})
    passed = bool(results) and set(results) == set(gates) and all(r.get("status") == "pass" for r in results.values())
    # Subset verification intentionally has CLI exit 1/partial; inspect complete required gate evidence.
    report["status"] = "pass" if passed and proc.returncode in (0, 1) else "fail"
    report["summary"] = "Required gates passed; human review pending" if report["status"] == "pass" else "Proposal verification failed"
    report["gates"] = results
    report["details"] = (proc.stdout+proc.stderr)[-16000:]
    (base/"proposal.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report
