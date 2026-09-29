"""Read sphinx-needs and legacy RST as data; never execute RST directives."""
from __future__ import annotations

import json
import re
from pathlib import Path

from .runtime import contained_path, workspace_path

DIRECTIVES = {"stakeholder_use_case": "SHUC", "sw_requirement": "SWRQ",
              "sw_architecture": "SWA", "sw_design": "DD", "unit_test": "UT",
              "integration_test": "IT", "qualification_test": "QT", "test_case": "TC"}
LINKS = ("derives_from", "satisfies", "refines", "verifies", "verified_by", "implements")
ID = re.compile(r"^(SHUC|SWRQ|SWA|DD|UT|IT|QT|TC)_[A-Za-z0-9_]+$")
HEADER = re.compile(r"^\.\. (\w+)::\s*(.*)$")
FIELD = re.compile(r"^\s+:([\w_-]+):\s*(.*)$")


def parse_rst(path: Path) -> tuple[list[dict], list[str]]:
    lines = path.read_text(encoding="utf-8-sig").splitlines()
    items, errors = [], []
    index = 0
    test_kind = ""
    while index < len(lines):
        if lines[index].startswith("Unit Test"):
            test_kind = "unit"
        elif lines[index].startswith("Integration Test"):
            test_kind = "integration"
        elif lines[index].startswith("Qualification Test"):
            test_kind = "qualification"
        match = HEADER.match(lines[index])
        if not match or match[1] not in DIRECTIVES:
            index += 1
            continue
        start, directive, title = index, match[1], match[2].strip()
        fields, body = {}, []
        index += 1
        while index < len(lines):
            line = lines[index]
            if line.strip() and not line[0].isspace():
                break
            field = FIELD.match(line)
            if field and not body:
                if field[1] in fields:
                    errors.append(f"{path.name}:{index+1}: duplicate option {field[1]}")
                fields[field[1]] = field[2].strip()
            elif line.strip():
                body.append(line[3:] if line.startswith("   ") else line.strip())
            elif body:
                body.append("")
            index += 1
        parts = title.split(None, 1)
        legacy_id = parts[0] if parts and ID.fullmatch(parts[0]) else ""
        need_id = fields.get("id", legacy_id)
        if legacy_id:
            title = parts[1] if len(parts) > 1 else fields.get("title", "")
        if not need_id or not ID.fullmatch(need_id):
            errors.append(f"{path.name}:{start+1}: missing or invalid explicit need ID")
            continue
        expected = DIRECTIVES[directive]
        if not need_id.startswith(expected+"_"):
            errors.append(f"{need_id}: ID prefix does not match directive {directive}")
        links = {k: [x.strip() for x in fields.get(k, "").split(",") if x.strip()] for k in LINKS if k in fields}
        items.append({"id": need_id, "type": expected, "title": title,
                      "description": "\n".join(body).strip(), "status": fields.get("status", "proposed"),
                      "links": links, "file": str(path), "line": start+1,
                      "author": fields.get("author", "unknown"), "reviewer": fields.get("reviewer", ""),
                      "version": fields.get("version", ""), "generated_by": fields.get("generated_by", ""),
                      "test_kind": fields.get("test_kind", test_kind if expected == "TC" else "")})
    return items, errors


def normalize_export(data: dict) -> dict[str, dict]:
    if not isinstance(data, dict):
        raise ValueError("Needs export must be an object")
    if "versions" in data:
        version = data.get("current_version")
        versions = data["versions"]
        if version not in versions:
            raise ValueError("Needs export has no matching current_version")
        data = versions[version]
    items = data.get("needs")
    if not isinstance(items, (dict, list)):
        raise ValueError("Needs export has no needs collection")
    records = items.values() if isinstance(items, dict) else items
    normalized = {}
    for raw in records:
        if not isinstance(raw, dict) or not ID.fullmatch(str(raw.get("id", ""))):
            raise ValueError("Invalid need record or identifier")
        item = dict(raw)
        iid = item["id"]
        if iid in normalized:
            raise ValueError(f"Duplicate ID {iid}")
        item["type"] = DIRECTIVES.get(item.get("type"), item.get("type", iid.split("_")[0]))
        if item["type"] != iid.split("_")[0]:
            raise ValueError(f"{iid}: type/ID mismatch")
        nested = item.get("links", {})
        links = dict(nested) if isinstance(nested, dict) else {}
        for key in LINKS:
            value = item.get(key, links.get(key, []))
            if not isinstance(value, list) or any(not isinstance(v, str) for v in value):
                raise ValueError(f"{iid}: {key} must be a list of IDs")
            if value:
                links[key] = value
        item["links"] = links
        normalized[iid] = item
    return normalized


def load_graph(workspace: str) -> tuple[dict[str, dict], list[str]]:
    root = workspace_path(workspace)
    files = sorted((root/"needs").glob("*.rst"))
    if files:
        records, errors = [], []
        for file in files:
            contained_path(root, file, must_exist=True)
            items, issues = parse_rst(file)
            records.extend(items)
            errors.extend(issues)
        try:
            return normalize_export({"needs": records}), errors
        except ValueError as exc:
            return {}, [*errors, str(exc)]
    for relative in ("needs/needs.json", "docs/_build/needs.json", "docs/_build/html/needs.json"):
        path = contained_path(root, relative)
        if path.is_file():
            try:
                return normalize_export(json.loads(path.read_text(encoding="utf-8-sig"))), []
            except (ValueError, KeyError, TypeError) as exc:
                return {}, [str(exc)]
    return {}, ["No requirements RST or needs.json found"]
