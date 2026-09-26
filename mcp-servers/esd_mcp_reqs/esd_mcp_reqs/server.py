"""
esd-mcp-reqs — MCP server for sphinx-needs requirements management (SWE.1-SWE.3).

Tools:
  parse_needs    — parse RST sphinx-needs files, return structured need graph
  create_need    — append a new need item to the appropriate RST file
  link_needs     — add a traceability link between two existing needs
  validate_needs — validate RST syntax and need ID uniqueness
"""
from __future__ import annotations

import asyncio
import json
import re
import time
import uuid
from pathlib import Path
from typing import Optional

from mcp.server.mcpserver import MCPServer
from pydantic import BaseModel

SERVER_NAME = "esd-mcp-reqs"
SERVER_VERSION = "0.1.0"

app = MCPServer(SERVER_NAME, version=SERVER_VERSION)

# Supported need types and their RST directive names
NEED_TYPES = {
    "SHUC": "stakeholder_use_case",
    "SWRQ": "sw_requirement",
    "SWA":  "sw_architecture",
    "DD":   "sw_design",
    "TC":   "test_case",
}

LINK_TYPES = {
    "derives_from": "derives_from",
    "satisfies":    "satisfies",
    "refines":      "refines",
    "verified_by":  "verified_by",
    "implements":   "implements",
}

RST_FILES: dict[str, str] = {
    "SHUC": "needs/stakeholder_use_cases.rst",
    "SWRQ": "needs/software_requirements.rst",
    "SWA":  "needs/architecture.rst",
    "DD":   "needs/design.rst",
    "TC":   "needs/test_cases.rst",
}


# ── Schemas ───────────────────────────────────────────────────────────────────

class NeedItem(BaseModel):
    id: str
    type: str
    title: str
    description: str
    status: str
    links: dict[str, list[str]]
    file: str
    line: int


class NeedsGraph(BaseModel):
    needs: list[NeedItem]
    total: int
    by_type: dict[str, int]
    parse_errors: list[str]


class CreateNeedResult(BaseModel):
    status: str
    id: str
    file: str
    message: str


class LinkNeedsResult(BaseModel):
    status: str
    from_id: str
    to_id: str
    link_type: str
    message: str


class ValidateResult(BaseModel):
    status: str
    errors: list[str]
    warnings: list[str]
    need_count: int


# ── Helpers ───────────────────────────────────────────────────────────────────

_NEED_HEADER_RE = re.compile(
    r"\.\. (?:stakeholder_use_case|sw_requirement|sw_architecture|sw_design|test_case)::\s+(.+)"
)
_FIELD_RE = re.compile(r"^\s+:(\w+):\s*(.*)")


def _parse_rst_file(path: Path) -> tuple[list[NeedItem], list[str]]:
    """Simple line-by-line RST sphinx-needs parser."""
    items: list[NeedItem] = []
    errors: list[str] = []
    if not path.exists():
        return items, errors

    lines = path.read_text(encoding="utf-8").splitlines()
    i = 0
    while i < len(lines):
        m = _NEED_HEADER_RE.match(lines[i])
        if m:
            raw_header = m.group(1).strip()
            # Format: "NEED_ID Title text" or just "NEED_ID"
            parts = raw_header.split(None, 1)
            need_id = parts[0]
            title = parts[1] if len(parts) > 1 else ""
            need_type = need_id.split("_")[0] if "_" in need_id else "UNKNOWN"
            fields: dict[str, str] = {}
            links: dict[str, list[str]] = {}
            description_lines: list[str] = []
            j = i + 1
            in_fields = True
            while j < len(lines):
                fm = _FIELD_RE.match(lines[j])
                if fm and in_fields:
                    key, val = fm.group(1), fm.group(2).strip()
                    if key in LINK_TYPES or key in ("derives_from", "satisfies", "refines", "verified_by"):
                        links[key] = [v.strip() for v in val.split(",") if v.strip()]
                    else:
                        fields[key] = val
                elif lines[j].strip() == "" and in_fields:
                    in_fields = False
                elif not in_fields and not _NEED_HEADER_RE.match(lines[j]):
                    description_lines.append(lines[j])
                else:
                    break
                j += 1
            items.append(NeedItem(
                id=need_id,
                type=need_type,
                title=title or fields.get("title", ""),
                description=" ".join(description_lines).strip(),
                status=fields.get("status", "proposed"),
                links=links,
                file=str(path),
                line=i + 1,
            ))
            i = j
        else:
            i += 1
    return items, errors


def _next_id(workspace: str, need_type: str) -> str:
    """Find the next available ID for a given need type."""
    rst_path = Path(workspace) / RST_FILES.get(need_type, f"needs/{need_type.lower()}.rst")
    existing, _ = _parse_rst_file(rst_path)
    all_nums = [
        int(m.group(1))
        for item in existing
        if (m := re.search(r"_(\d+)$", item.id))
    ]
    next_num = (max(all_nums) + 1) if all_nums else 1
    return f"{need_type}_{next_num:03d}"


def _rst_directive(need_type: str, need_id: str, title: str, description: str,
                   status: str, links: dict[str, list[str]], extra: dict[str, str]) -> str:
    directive = NEED_TYPES.get(need_type, need_type.lower())
    lines = [f".. {directive}:: {need_id} {title}", f"   :status: {status}"]
    for link_type, targets in links.items():
        lines.append(f"   :{link_type}: {', '.join(targets)}")
    for k, v in extra.items():
        lines.append(f"   :{k}: {v}")
    lines.append("")
    if description:
        for para in description.split("\n"):
            lines.append(f"   {para}" if para.strip() else "")
    lines.append("")
    return "\n".join(lines)


# ── Tools ─────────────────────────────────────────────────────────────────────

@app.tool()
async def parse_needs(workspace: str) -> str:
    """Parse all sphinx-needs RST files in the workspace and return the need graph."""
    t0 = time.monotonic()
    all_items: list[NeedItem] = []
    all_errors: list[str] = []
    needs_dir = Path(workspace) / "needs"
    if needs_dir.exists():
        for rst_file in sorted(needs_dir.glob("*.rst")):
            items, errors = _parse_rst_file(rst_file)
            all_items.extend(items)
            all_errors.extend(errors)

    by_type: dict[str, int] = {}
    for item in all_items:
        by_type[item.type] = by_type.get(item.type, 0) + 1

    result = NeedsGraph(
        needs=all_items, total=len(all_items), by_type=by_type, parse_errors=all_errors
    )
    return result.model_dump_json(indent=2)


@app.tool()
async def create_need(
    workspace: str,
    need_type: str,
    title: str,
    description: str,
    status: str = "proposed",
    links: Optional[dict[str, list[str]]] = None,
    extra_fields: Optional[dict[str, str]] = None,
    need_id: Optional[str] = None,
) -> str:
    """Append a new need item to the appropriate RST file."""
    if need_type not in NEED_TYPES:
        return CreateNeedResult(
            status="error", id="", file="",
            message=f"Unknown need type '{need_type}'. Valid: {list(NEED_TYPES.keys())}",
        ).model_dump_json(indent=2)

    effective_id = need_id or _next_id(workspace, need_type)
    rst_rel = RST_FILES.get(need_type, f"needs/{need_type.lower()}.rst")
    rst_path = Path(workspace) / rst_rel
    rst_path.parent.mkdir(parents=True, exist_ok=True)

    if not rst_path.exists():
        heading = f"{need_type} Items"
        rst_path.write_text(f"{heading}\n{'=' * len(heading)}\n\n", encoding="utf-8")

    block = _rst_directive(
        need_type, effective_id, title, description, status,
        links or {}, extra_fields or {},
    )
    with rst_path.open("a", encoding="utf-8") as f:
        f.write(block)

    return CreateNeedResult(
        status="created", id=effective_id, file=rst_rel,
        message=f"Created {effective_id} in {rst_rel}",
    ).model_dump_json(indent=2)


@app.tool()
async def link_needs(
    workspace: str,
    from_id: str,
    to_id: str,
    link_type: str,
) -> str:
    """Add a traceability link from one need to another by editing the RST file."""
    if link_type not in LINK_TYPES:
        return LinkNeedsResult(
            status="error", from_id=from_id, to_id=to_id, link_type=link_type,
            message=f"Unknown link type '{link_type}'. Valid: {list(LINK_TYPES.keys())}",
        ).model_dump_json(indent=2)

    from_type = from_id.split("_")[0] if "_" in from_id else ""
    rst_rel = RST_FILES.get(from_type, "")
    if not rst_rel:
        return LinkNeedsResult(
            status="error", from_id=from_id, to_id=to_id, link_type=link_type,
            message=f"Cannot determine RST file for ID prefix '{from_type}'",
        ).model_dump_json(indent=2)

    rst_path = Path(workspace) / rst_rel
    if not rst_path.exists():
        return LinkNeedsResult(
            status="error", from_id=from_id, to_id=to_id, link_type=link_type,
            message=f"RST file not found: {rst_rel}",
        ).model_dump_json(indent=2)

    content = rst_path.read_text(encoding="utf-8")
    # Find the need directive block and inject or extend the link field
    pattern = re.compile(
        rf"(\.\. (?:{NEED_TYPES.get(from_type, r'\S+')})::\s+{re.escape(from_id)}[^\n]*\n)"
        rf"((?:\s+:[^:]+:[^\n]*\n)*)",
        re.MULTILINE,
    )
    match = pattern.search(content)
    if not match:
        return LinkNeedsResult(
            status="error", from_id=from_id, to_id=to_id, link_type=link_type,
            message=f"{from_id} not found in {rst_rel}",
        ).model_dump_json(indent=2)

    fields_block = match.group(2)
    link_re = re.compile(rf"(\s+:{re.escape(link_type)}:\s*)([^\n]+)")
    link_match = link_re.search(fields_block)

    if link_match:
        existing = link_match.group(2)
        if to_id not in existing:
            new_fields = fields_block.replace(
                link_match.group(0),
                f"{link_match.group(1)}{existing}, {to_id}",
            )
        else:
            new_fields = fields_block
    else:
        new_fields = fields_block + f"   :{link_type}: {to_id}\n"

    new_content = content[:match.start(2)] + new_fields + content[match.end(2):]
    rst_path.write_text(new_content, encoding="utf-8")

    return LinkNeedsResult(
        status="linked", from_id=from_id, to_id=to_id, link_type=link_type,
        message=f"Added {link_type} link: {from_id} → {to_id}",
    ).model_dump_json(indent=2)


@app.tool()
async def validate_needs(workspace: str) -> str:
    """Validate RST syntax and need ID uniqueness across all need files."""
    errors: list[str] = []
    warnings: list[str] = []
    all_ids: list[str] = []
    needs_dir = Path(workspace) / "needs"

    if not needs_dir.exists():
        return ValidateResult(
            status="warn", errors=[], warnings=["needs/ directory not found"],
            need_count=0,
        ).model_dump_json(indent=2)

    for rst_file in sorted(needs_dir.glob("*.rst")):
        items, parse_errors = _parse_rst_file(rst_file)
        errors.extend(parse_errors)
        for item in items:
            if item.id in all_ids:
                errors.append(f"Duplicate ID {item.id} in {rst_file.name}:{item.line}")
            all_ids.append(item.id)
            if not item.title:
                warnings.append(f"{item.id} has no title ({rst_file.name}:{item.line})")
            if item.status not in ("proposed", "approved", "rejected", "deprecated"):
                warnings.append(f"{item.id} has unknown status '{item.status}'")

    # Check dangling links
    id_set = set(all_ids)
    needs_dir2 = Path(workspace) / "needs"
    for rst_file in sorted(needs_dir2.glob("*.rst")):
        items, _ = _parse_rst_file(rst_file)
        for item in items:
            for link_type, targets in item.links.items():
                for target in targets:
                    if target and target not in id_set:
                        errors.append(
                            f"{item.id} has dangling {link_type} link to '{target}'"
                        )

    return ValidateResult(
        status="pass" if not errors else "fail",
        errors=errors, warnings=warnings, need_count=len(all_ids),
    ).model_dump_json(indent=2)


# ── Entry point ───────────────────────────────────────────────────────────────

def main() -> None:
    asyncio.run(app.run_stdio_async())


if __name__ == "__main__":
    main()
