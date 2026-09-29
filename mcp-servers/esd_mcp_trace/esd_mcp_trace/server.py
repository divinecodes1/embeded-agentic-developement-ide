"""Traceability checking with explicit milestone profiles and full-graph validation."""
from __future__ import annotations

import asyncio
import json
import re
import time
import uuid
from pathlib import Path

from esd_mcp_common import MCPServer, contained_path, workspace_path, write_evidence
from esd_mcp_common.needs import load_graph, normalize_export
from pydantic import BaseModel

SERVER_NAME = "esd-mcp-trace"
SERVER_VERSION = "0.1.0"
app = MCPServer(SERVER_NAME, version=SERVER_VERSION)
ALL_RULES = ["R1", "R2", "R3", "R4", "R5", "R6", "R7"]

class Violation(BaseModel):
    rule: str
    item_id: str
    message: str

class GapReportResult(BaseModel):
    status: str
    summary: str
    violations: list[Violation]
    matrix_path: str | None
    rules_checked: list[str]
    rules_not_checked: list[str]
    need_count: int
    tool_versions: dict[str, str]
    duration_ms: int

def _load_needs(workspace: str) -> dict:
    items, errors = load_graph(workspace)
    return {"needs": items, "errors": errors}

def _tags(root: Path, directory: str, annotation: str) -> dict[str, list[str]]:
    tags = {}
    for file in sorted((root/directory).rglob("*")):
        if file.is_file() and file.suffix in {".c", ".cpp", ".h", ".hpp"}:
            contained_path(root, file, must_exist=True)
            text = file.read_text(encoding="utf-8", errors="replace")
            # Tags must be inside a C/C++ comment, never merely string literals.
            comments = re.findall(r"/\*[\s\S]*?\*/|//[^\n]*", text)
            for comment in comments:
                for match in re.finditer(r"@"+annotation+r"\s+((?:[A-Z]+_[A-Za-z0-9_]+(?:\s*,\s*|\s+)?)+)", comment):
                    for iid in re.findall(r"[A-Z]+_[A-Za-z0-9_]+", match[1]):
                        tags.setdefault(iid, []).append(file.relative_to(root).as_posix())
    return tags

def _check_rules(needs: dict, changed_ids: list[str] | None = None, workspace: str | None = None,
                 rules: list[str] | None = None) -> list[Violation]:
    items = normalize_export(needs)
    selected = set(rules or ALL_RULES[:4])
    violations = []
    def issue(rule, iid, message):
        if rule in selected:
            violations.append(Violation(rule=rule, item_id=iid, message=message))
    def ids(kind):
        return {k for k, v in items.items() if v["type"] == kind}
    def links(iid, key):
        return items[iid].get("links", {}).get(key, [])
    for iid in ids("SWRQ"):
        upward = links(iid, "derives_from")
        if not upward or any(t not in ids("SHUC") for t in upward):
            issue("R1", iid, "Requirement must derive from existing stakeholder needs")
        if not any(iid in links(swa, "satisfies") for swa in ids("SWA")):
            issue("R2", iid, "Requirement is not allocated to an architecture element")
    for iid in ids("SWA"):
        if any(t not in ids("SWRQ") for t in links(iid, "satisfies")):
            issue("R2", iid, "Architecture contains an invalid requirement link")
        if not any(iid in links(dd, "refines") for dd in ids("DD")):
            issue("R3", iid, "Architecture is not refined by detailed design")
    for iid in ids("DD"):
        if not links(iid, "refines") or any(t not in ids("SWA") for t in links(iid, "refines")):
            issue("R3", iid, "Design must refine existing architecture")
    root = workspace_path(workspace) if workspace else None
    implemented = _tags(root, "src", "implements") if root else {}
    unit_tags = _tags(root, "tests/unit", "verifies") if root else {}
    for iid in ids("DD"):
        if not implemented.get(iid):
            issue("R4", iid, "Design has no tagged source implementation")
        declared_ut = [ut for ut in ids("UT") if iid in links(ut, "verifies")]
        legacy_ut = [ut for ut, n in items.items() if n["type"] == "TC" and n.get("test_kind") == "unit"
                     and iid in (links(ut, "verifies")+links(ut, "verified_by"))]
        if not unit_tags.get(iid) and not any(unit_tags.get(ut) for ut in declared_ut+legacy_ut):
            issue("R4", iid, "Design has no tagged unit-test implementation")
    for iid in ids("SWA"):
        if not any(iid in links(it, "verifies") for it in ids("IT")):
            issue("R5", iid, "Architecture interface lacks an integration-test case")
    # Passing qualification results require explicit JUnit evidence, not a need's status.
    qt_passed = set()
    if root and "R6" in selected:
        import xml.etree.ElementTree as ET
        for report in (root/"evidence").glob("qualification-*.xml"):
            contained_path(root, report, must_exist=True)
            text = report.read_text(encoding="utf-8")
            if "<!DOCTYPE" in text or "<!ENTITY" in text:
                continue
            try:
                for case in ET.fromstring(text).iter("testcase"):
                    if case.find("failure") is None and case.find("error") is None and case.find("skipped") is None:
                        qt_passed.update(re.findall(r"QT_[A-Za-z0-9_]+", case.get("name", "")))
            except ET.ParseError:
                continue
    for iid in ids("SWRQ"):
        if not any(iid in links(qt, "verifies") and qt in qt_passed for qt in ids("QT")):
            issue("R6", iid, "Requirement has no qualification case with passing JUnit evidence")
    if root and "R7" in selected:
        tagged = {file for files in implemented.values() for file in files}
        for source in sorted((root/"src").rglob("*.c")):
            if source.relative_to(root).as_posix() not in tagged:
                issue("R7", source.relative_to(root).as_posix(), "Production source is missing a design tag")
        for iid in implemented:
            if iid not in ids("DD"):
                issue("R7", iid, "Source references a nonexistent design")
    # Keep the complete graph while validating; filter only the resulting diagnostics.
    if changed_ids is not None:
        if not changed_ids or any(iid not in items for iid in changed_ids):
            violations.append(Violation(rule="R0", item_id="changed_ids", message="Changed IDs must identify existing needs"))
        violations = [v for v in violations if v.rule == "R0" or v.item_id in changed_ids]
    return sorted(violations, key=lambda v: (v.rule, v.item_id, v.message))

@app.tool()
async def gap_report(workspace: str, changed_ids: list[str] | None = None,
                     rules: list[str] | None = None) -> str:
    """Check selected rules (default M3: R1-R4); report exactly which rules were evaluated."""
    start = time.monotonic()
    root = workspace_path(workspace)
    checked = rules if rules is not None else ALL_RULES[:4]
    if not checked or len(set(checked)) != len(checked) or set(checked)-set(ALL_RULES):
        raise ValueError("Select distinct known trace rules")
    items, errors = load_graph(workspace)
    violations = [Violation(rule="R0", item_id="needs", message=e) for e in errors]
    if not items:
        violations.append(Violation(rule="R0", item_id="needs", message="No needs were loaded; trace completeness cannot be established"))
    if items:
        violations.extend(_check_rules({"needs": items}, changed_ids, workspace, checked))
    evidence = write_evidence(root, f"trace-{uuid.uuid4().hex}.json",
                              {"rules_checked": checked, "need_count": len(items),
                               "violations": [v.model_dump() for v in violations], "needs": items})
    return GapReportResult(status="fail" if violations else "pass",
                           summary=f"{len(items)} needs; {len(violations)} violations; checked {', '.join(checked)}",
                           violations=violations, matrix_path=str(evidence), rules_checked=checked,
                           rules_not_checked=[r for r in ALL_RULES if r not in checked], need_count=len(items),
                           tool_versions={SERVER_NAME: SERVER_VERSION}, duration_ms=int((time.monotonic()-start)*1000)).model_dump_json()

@app.tool()
async def matrix_export(workspace: str) -> str:
    items, errors = load_graph(workspace)
    if errors:
        raise ValueError("; ".join(errors))
    return json.dumps(items)

def main() -> None:
    asyncio.run(app.run_stdio_async())

if __name__ == "__main__":
    main()
