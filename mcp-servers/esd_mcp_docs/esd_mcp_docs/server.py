"""
esd-mcp-docs — MCP server for documentation generation (SWE.3+).

Tools:
  build_docs          — run sphinx-build, return build status + warnings
  generate_design_doc — scaffold a component design RST from DD_ needs
  export_matrix       — export traceability matrix to CSV/RST table
"""
from __future__ import annotations

import asyncio
import json
import re
import shutil
import subprocess
import time
import uuid
from pathlib import Path
from typing import Optional

from mcp.server.mcpserver import MCPServer
from pydantic import BaseModel

SERVER_NAME = "esd-mcp-docs"
SERVER_VERSION = "0.1.0"

app = MCPServer(SERVER_NAME, version=SERVER_VERSION)


# ── Schemas ───────────────────────────────────────────────────────────────────

class BuildResult(BaseModel):
    status: str
    warnings: list[str]
    errors: list[str]
    output_dir: Optional[str]
    duration_ms: int
    needs_json_path: Optional[str]


class DesignDocResult(BaseModel):
    status: str
    rst_path: str
    dd_ids: list[str]
    message: str


class MatrixRow(BaseModel):
    id: str
    type: str
    title: str
    links: dict[str, list[str]]


class MatrixResult(BaseModel):
    status: str
    rows: list[MatrixRow]
    csv_path: Optional[str]
    rst_path: Optional[str]
    total: int


# ── Helpers ───────────────────────────────────────────────────────────────────

def _find_sphinx_conf(workspace: str) -> Optional[Path]:
    for candidate in ["docs/conf.py", "doc/conf.py", "conf.py"]:
        p = Path(workspace) / candidate
        if p.exists():
            return p
    return None


def _scaffold_conf(workspace: str) -> Path:
    docs_dir = Path(workspace) / "docs"
    docs_dir.mkdir(exist_ok=True)
    conf = docs_dir / "conf.py"
    if not conf.exists():
        conf.write_text(
            'extensions = ["sphinx_needs"]\n'
            'needs_types = [\n'
            '    {"directive": "stakeholder_use_case", "title": "Use Case", "prefix": "SHUC_", "color": "#BFD8D2", "style": "card"},\n'
            '    {"directive": "sw_requirement",       "title": "SW Req",   "prefix": "SWRQ_", "color": "#FEDCD2", "style": "card"},\n'
            '    {"directive": "sw_architecture",      "title": "SW Arch",  "prefix": "SWA_",  "color": "#DF744A", "style": "card"},\n'
            '    {"directive": "sw_design",            "title": "SW Design","prefix": "DD_",   "color": "#DCB239", "style": "card"},\n'
            '    {"directive": "test_case",            "title": "Test Case","prefix": "TC_",   "color": "#639B45", "style": "card"},\n'
            ']\n'
            'needs_extra_links = [\n'
            '    {"option": "derives_from", "incoming": "is_origin_of",  "outgoing": "derives_from"},\n'
            '    {"option": "satisfies",    "incoming": "is_satisfied_by","outgoing": "satisfies"},\n'
            '    {"option": "refines",      "incoming": "is_refined_by", "outgoing": "refines"},\n'
            '    {"option": "verified_by",  "incoming": "verifies",      "outgoing": "verified_by"},\n'
            ']\n'
            'needs_build_json = True\n'
            'project = "ESD AI Example"\n'
            'html_theme = "alabaster"\n',
            encoding="utf-8",
        )
    index = docs_dir / "index.rst"
    if not index.exists():
        index.write_text(
            "ESD AI Documentation\n"
            "====================\n\n"
            ".. toctree::\n"
            "   :maxdepth: 2\n\n"
            "   ../needs/stakeholder_use_cases\n"
            "   ../needs/software_requirements\n"
            "   ../needs/architecture\n"
            "   ../needs/design\n"
            "   ../needs/test_cases\n",
            encoding="utf-8",
        )
    return conf


# ── Tools ─────────────────────────────────────────────────────────────────────

@app.tool()
async def build_docs(workspace: str, builder: str = "html") -> str:
    """Run sphinx-build and return warnings/errors + path to needs.json."""
    conf = _find_sphinx_conf(workspace)
    if conf is None:
        conf = _scaffold_conf(workspace)

    docs_src = conf.parent
    out_dir = Path(workspace) / "docs" / "_build" / builder

    if not shutil.which("sphinx-build"):
        return BuildResult(
            status="error", warnings=[], errors=["sphinx-build not found in PATH"],
            output_dir=None, duration_ms=0, needs_json_path=None,
        ).model_dump_json(indent=2)

    t0 = time.monotonic()
    proc = subprocess.run(
        ["sphinx-build", "-b", builder, str(docs_src), str(out_dir), "-W", "--keep-going"],
        cwd=workspace, capture_output=True, text=True, timeout=300,
    )
    duration = int((time.monotonic() - t0) * 1000)

    warnings: list[str] = []
    errors: list[str] = []
    for line in (proc.stdout + proc.stderr).splitlines():
        if "WARNING" in line:
            warnings.append(line.strip())
        elif "ERROR" in line or proc.returncode != 0:
            errors.append(line.strip())

    needs_json = out_dir / "needs.json"
    return BuildResult(
        status="pass" if proc.returncode == 0 else "fail",
        warnings=warnings, errors=errors,
        output_dir=str(out_dir),
        duration_ms=duration,
        needs_json_path=str(needs_json) if needs_json.exists() else None,
    ).model_dump_json(indent=2)


@app.tool()
async def generate_design_doc(
    workspace: str,
    component: str,
    swa_ids: Optional[list[str]] = None,
) -> str:
    """Scaffold a component design RST from DD_ needs for a given component."""
    needs_dir = Path(workspace) / "needs"
    needs_dir.mkdir(parents=True, exist_ok=True)
    design_rst = needs_dir / "design.rst"

    if not design_rst.exists():
        design_rst.write_text(
            "Software Detailed Design\n"
            "========================\n\n"
            ".. contents:: Table of Contents\n"
            "   :local:\n\n",
            encoding="utf-8",
        )

    component_slug = re.sub(r"\W+", "_", component.lower())
    section = (
        f"\n{component}\n"
        f"{'~' * len(component)}\n\n"
        f".. note:: Design items for the **{component}** component.\n\n"
    )

    if swa_ids:
        for swa_id in swa_ids:
            section += (
                f".. sw_design:: DD_{component_slug}_001 {component} Design\n"
                f"   :status: proposed\n"
                f"   :refines: {swa_id}\n\n"
                f"   Detailed design for {component} component derived from {swa_id}.\n"
                f"   Fill in: algorithm, data structures, error handling.\n\n"
            )

    with design_rst.open("a", encoding="utf-8") as f:
        f.write(section)

    return DesignDocResult(
        status="created",
        rst_path=str(design_rst),
        dd_ids=[f"DD_{component_slug}_001"] if swa_ids else [],
        message=f"Design scaffold written for '{component}' with {len(swa_ids or [])} SWA links",
    ).model_dump_json(indent=2)


@app.tool()
async def export_matrix(
    workspace: str,
    format: str = "csv",
) -> str:
    """Export the full traceability matrix from needs.json to CSV or RST table."""
    needs_json_candidates = [
        Path(workspace) / "docs" / "_build" / "html" / "needs.json",
        Path(workspace) / "needs" / "needs.json",
    ]
    needs_data: dict = {}
    for candidate in needs_json_candidates:
        if candidate.exists():
            needs_data = json.loads(candidate.read_text())
            break

    rows: list[MatrixRow] = []
    for need_id, need in needs_data.get("needs", {}).items():
        rows.append(MatrixRow(
            id=need_id,
            type=need_id.split("_")[0] if "_" in need_id else "UNKNOWN",
            title=need.get("title", ""),
            links={k: v for k, v in need.items() if isinstance(v, list) and k not in ("options",)},
        ))

    out_dir = Path(workspace) / "evidence"
    out_dir.mkdir(parents=True, exist_ok=True)
    slug = uuid.uuid4().hex[:8]
    csv_path = rst_path = None

    if format in ("csv", "both"):
        csv_path = str(out_dir / f"trace-matrix-{slug}.csv")
        lines = ["ID,Type,Title,derives_from,satisfies,refines,verified_by"]
        for row in rows:
            lines.append(",".join([
                row.id, row.type, f'"{row.title}"',
                "|".join(row.links.get("derives_from", [])),
                "|".join(row.links.get("satisfies", [])),
                "|".join(row.links.get("refines", [])),
                "|".join(row.links.get("verified_by", [])),
            ]))
        Path(csv_path).write_text("\n".join(lines), encoding="utf-8")

    if format in ("rst", "both"):
        rst_path = str(out_dir / f"trace-matrix-{slug}.rst")
        lines = [
            "Traceability Matrix", "=" * 20, "",
            ".. list-table::", "   :header-rows: 1", "",
            "   * - ID", "     - Title", "     - derives_from", "     - satisfies",
        ]
        for row in rows:
            lines += [
                f"   * - {row.id}",
                f"     - {row.title}",
                f"     - {', '.join(row.links.get('derives_from', []))}",
                f"     - {', '.join(row.links.get('satisfies', []))}",
            ]
        Path(rst_path).write_text("\n".join(lines), encoding="utf-8")

    return MatrixResult(
        status="pass" if rows else "warn",
        rows=rows, csv_path=csv_path, rst_path=rst_path, total=len(rows),
    ).model_dump_json(indent=2)


# ── Entry point ───────────────────────────────────────────────────────────────

def main() -> None:
    asyncio.run(app.run_stdio_async())


if __name__ == "__main__":
    main()
