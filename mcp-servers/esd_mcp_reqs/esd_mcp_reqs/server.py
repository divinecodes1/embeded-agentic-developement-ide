"""Requirements authoring with explicit IDs, typed links and human approval boundaries."""
from __future__ import annotations

import asyncio
import json
import os
import re

from esd_mcp_common import MCPServer, contained_path, workspace_path
from esd_mcp_common.needs import DIRECTIVES, ID, LINKS, parse_rst

SERVER_NAME = "esd-mcp-reqs"
SERVER_VERSION = "0.1.0"
app = MCPServer(SERVER_NAME, version=SERVER_VERSION)
NEED_TYPES = {kind: directive for directive, kind in DIRECTIVES.items()}
LINK_TYPES = {k: k for k in LINKS}
RST_FILES = {"SHUC": "needs/stakeholder_use_cases.rst", "SWRQ": "needs/software_requirements.rst",
             "SWA": "needs/architecture.rst", "DD": "needs/design.rst", "TC": "needs/test_cases.rst",
             "UT": "needs/unit_tests.rst", "IT": "needs/integration_tests.rst", "QT": "needs/qualification_tests.rst"}
RELATIONS = {"derives_from": ({"SWRQ"}, {"SHUC"}), "satisfies": ({"SWA", "TC"}, {"SWRQ"}),
             "refines": ({"DD"}, {"SWA"}), "verifies": ({"UT", "IT", "QT", "TC"}, {"DD", "SWA", "SWRQ"}),
             "verified_by": ({"DD", "SWA", "SWRQ", "TC"}, {"UT", "IT", "QT", "TC", "DD", "SWA", "SWRQ"})}

def _items(workspace: str):
    root = workspace_path(workspace)
    records, errors = [], []
    for file in sorted((root/"needs").glob("*.rst")):
        contained_path(root, file, must_exist=True)
        items, issues = parse_rst(file)
        records.extend(items)
        errors.extend(issues)
    seen = set()
    for item in records:
        if item["id"] in seen:
            errors.append(f"Duplicate ID {item['id']}")
        seen.add(item["id"])
    return records, errors

def _link_error(source: dict, target: dict, kind: str) -> str | None:
    if kind not in RELATIONS:
        return f"Unknown or unsupported link type {kind}"
    origins, destinations = RELATIONS[kind]
    if source["type"] not in origins or target["type"] not in destinations:
        return f"Invalid {kind} edge: {source['type']} -> {target['type']}"
    expected = {"UT": "DD", "IT": "SWA", "QT": "SWRQ"}
    if kind == "verifies" and source["type"] in expected and target["type"] != expected[source["type"]]:
        return f"{source['type']} must verify {expected[source['type']]}"
    return None

def _error(message, **extra):
    return json.dumps({"status": "error", "message": message, "summary": message, **extra})

@app.tool()
async def parse_needs(workspace: str) -> str:
    records, errors = _items(workspace)
    by_type = {}
    for item in records:
        by_type[item["type"]] = by_type.get(item["type"], 0)+1
    return json.dumps({"status": "fail" if errors else "pass", "needs": records, "total": len(records),
                       "by_type": by_type, "parse_errors": errors})

@app.tool()
async def create_need(workspace: str, need_type: str, title: str, description: str, status: str = "proposed",
                      links: dict[str, list[str]] | None = None, extra_fields: dict[str, str] | None = None,
                      need_id: str | None = None) -> str:
    """Create a draft artifact. Approval cannot be created or assigned by this tool."""
    root = workspace_path(workspace)
    if need_type not in NEED_TYPES:
        return _error("Unknown need type", id="", file="")
    if status not in {"proposed", "draft", "review"}:
        return _error("Agent tools cannot approve, reject or baseline artifacts", id="", file="")
    if not title.strip() or "\n" in title or "\r" in title or len(title) > 300:
        return _error("Title must be one nonempty line of at most 300 characters", id="", file="")
    extras = extra_fields or {}
    if set(extras)-{"rationale", "acceptance_criteria", "version", "test_kind"}:
        return _error("Unsupported metadata; identity and review fields cannot be overridden", id="", file="")
    if any("\n" in value or "\r" in value for value in extras.values()):
        return _error("Metadata options must be single-line strings", id="", file="")
    if len(description) > 100000:
        return _error("Description exceeds the artifact size limit", id="", file="")
    folder = contained_path(root, "needs")
    folder.mkdir(exist_ok=True)
    lock = contained_path(root, "needs/.esd-authoring.lock")
    try:
        fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    except FileExistsError:
        return _error("Another author is updating needs; retry after that transaction finishes", id="", file="")
    try:
        os.close(fd)
        records, errors = _items(workspace)
        if errors:
            return _error("; ".join(errors), id="", file="")
        graph = {n["id"]: n for n in records}
        numbers = [int(m[1]) for n in records if (m := re.fullmatch(need_type+r"_(\d+)", n["id"]))]
        effective_id = need_id or f"{need_type}_{max(numbers, default=0)+1:03d}"
        if not ID.fullmatch(effective_id) or not effective_id.startswith(need_type+"_") or effective_id in graph:
            return _error("ID must be unique, valid, and match the requested need type", id="", file="")
        for kind, targets in (links or {}).items():
            for target in targets:
                if target not in graph:
                    return _error(f"Dangling {kind} link to {target}", id="", file="")
                issue = _link_error({"type": need_type}, graph[target], kind)
                if issue:
                    return _error(issue, id="", file="")
        path = contained_path(root, RST_FILES[need_type])
        prefix = path.read_text(encoding="utf-8") if path.exists() else f"{need_type} Items\n{'='*(len(need_type)+6)}\n\n"
        fields = {"id": effective_id, "status": status, "author": "agent", **extras}
        block = [f".. {NEED_TYPES[need_type]}:: {title}"]
        block.extend(f"   :{key}: {value}" for key, value in fields.items())
        block.extend(f"   :{kind}: {', '.join(targets)}" for kind, targets in (links or {}).items())
        block.extend(["", *("   "+line if line else "" for line in description.splitlines()), "", ""])
        temp = path.with_suffix(".rst.tmp")
        contained_path(root, temp)
        temp.write_text(prefix.rstrip()+"\n\n"+"\n".join(block), encoding="utf-8")
        os.replace(temp, path)
        return json.dumps({"status": "created", "id": effective_id, "file": RST_FILES[need_type],
                           "message": f"Created proposed artifact {effective_id}; human review required"})
    finally:
        lock.unlink()

@app.tool()
async def link_needs(workspace: str, from_id: str, to_id: str, link_type: str) -> str:
    root = workspace_path(workspace)
    records, errors = _items(workspace)
    graph = {n["id"]: n for n in records}
    if errors or from_id not in graph or to_id not in graph:
        return _error("; ".join(errors) or "Both link endpoints must exist", from_id=from_id, to_id=to_id, link_type=link_type)
    source, target = graph[from_id], graph[to_id]
    if source["status"] == "approved":
        return _error("Approved artifacts are immutable to agents; propose a reviewed revision", from_id=from_id, to_id=to_id, link_type=link_type)
    issue = _link_error(source, target, link_type)
    if issue:
        return _error(issue, from_id=from_id, to_id=to_id, link_type=link_type)
    path = contained_path(root, source["file"], must_exist=True)
    lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
    start = source["line"]
    end = start
    while end < len(lines) and (not lines[end].strip() or lines[end][0].isspace()):
        end += 1
    block = "".join(lines[start:end])
    values = source["links"].get(link_type, [])
    if to_id not in values:
        values.append(to_id)
    option = f"   :{link_type}: {', '.join(values)}\n"
    pattern = re.compile(r"^\s+:"+re.escape(link_type)+r":[^\n]*\n", re.MULTILINE)
    block = pattern.sub(option, block, count=1) if pattern.search(block) else option+block
    lines[start:end] = [block]
    path.write_text("".join(lines), encoding="utf-8")
    return json.dumps({"status": "linked", "from_id": from_id, "to_id": to_id, "link_type": link_type,
                       "message": f"Linked {from_id} to {to_id}"})

@app.tool()
async def validate_needs(workspace: str, strict: bool = False) -> str:
    records, errors = _items(workspace)
    warnings = []
    graph = {n["id"]: n for n in records}
    if not records:
        errors.append("No need artifacts found")
    for item in records:
        if not item["title"]:
            errors.append(f"{item['id']}: missing title")
        if item["status"] not in {"draft", "review", "proposed", "approved", "rejected", "deprecated"}:
            errors.append(f"{item['id']}: unknown lifecycle status")
        for kind, targets in item["links"].items():
            for target in targets:
                if target not in graph:
                    errors.append(f"{item['id']}: dangling {kind} link to {target}")
                else:
                    issue = _link_error(item, graph[target], kind)
                    if issue:
                        errors.append(f"{item['id']}: {issue}")
        if item["type"] == "SWRQ":
            if not re.search(r"\bshall\b", item["title"]+" "+item["description"], re.IGNORECASE):
                warnings.append(f"{item['id']}: requirement lacks a SHALL statement")
            if re.search(r"\b(fast|user-friendly|as appropriate|etc\.?|TBD)\b", item["title"]+" "+item["description"], re.IGNORECASE):
                warnings.append(f"{item['id']}: ambiguous or unfinished requirement wording")
        if strict:
            for field in ("author", "version"):
                if not item.get(field) or item[field] == "unknown":
                    errors.append(f"{item['id']}: missing {field}")
            if item["status"] == "approved" and not item.get("reviewer"):
                errors.append(f"{item['id']}: approved item lacks a human reviewer")
    return json.dumps({"status": "fail" if errors or (strict and warnings) else "pass",
                       "errors": errors, "warnings": warnings, "need_count": len(records)})

@app.tool()
async def export_needs(workspace: str) -> str:
    """Write a validated normalized graph for host integrations and documentation."""
    from esd_mcp_common import write_evidence
    records, errors = _items(workspace)
    if errors or not records:
        return _error("; ".join(errors) or "No needs found")
    path = write_evidence(workspace_path(workspace), "needs.json", {"needs": {n["id"]: n for n in records}})
    return json.dumps({"status": "pass", "summary": f"Exported {len(records)} needs", "evidence_path": str(path)})

def main() -> None:
    asyncio.run(app.run_stdio_async())

if __name__ == "__main__":
    main()
