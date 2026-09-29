# ADR-003: Artifacts as Code — sphinx-needs as Requirements Tool

**Date:** 2026-09-26
**Status:** Proposed
**Author:** Dhruvi Vaishnav

---

## Context

ESD AI manages requirements (SWRQ), architecture (SWA), detailed design (DD),
and test cases (UT/IT/QT) as first-class artifacts. These must be:
- Version-controlled in Git alongside source code
- Machine-readable for automated traceability checks (esd-mcp-trace)
- Exportable to standard formats (ReqIF for automotive tool exchange)
- Linked bidirectionally: SHUC ← SWRQ → SWA → DD → UT/IT/QT

Candidates:

1. **sphinx-needs** — RST/Python-based "needs" objects. Each need is a typed,
   attributed, linkable item in a `.rst` file. Compiles to HTML/PDF.
   Exports to JSON (needs.json) for machine consumption.
   ReqIF export via sphinx-needs-reqif.

2. **StrictDoc** — Markdown/SDOC format, purpose-built for requirements.
   Simpler syntax, built-in ReqIF/Excel export, no Sphinx dependency.
   Smaller ecosystem but growing.

3. **Doorstep / Lobster** — YAML-based; primarily for traceability, not
   full requirements management.

4. **Plain Markdown + YAML front-matter** — Maximum flexibility but requires
   building all tooling from scratch.

---

## Decision (Proposed — open decision D2)

**Use sphinx-needs** for v1.0, with the open decision D2 to be resolved before
milestone M3.

Rationale:
- Mature ecosystem, active maintainers (useblocks).
- `needs.json` export is straightforward to parse in esd-mcp-trace.
- ReqIF export is available (sphinx-needs-reqif).
- CI integration is standard Sphinx build.
- StrictDoc is a strong alternative; if sphinx-needs proves unwieldy for
  non-Python users the migration path is defined data (SDOC ≈ RST needs).

---

## Need Types

| Type | Prefix | Links to |
|---|---|---|
| SHUC | SHUC_ | — |
| SWRQ | SWRQ_ | derives_from → SHUC |
| SWA | SWA_ | satisfies → SWRQ |
| DD | DD_ | refines → SWA |
| UT | UT_ | verifies → DD |
| IT | IT_ | verifies → SWA |
| QT | QT_ | verifies → SWRQ |
| CODE | (tag) | implements → DD (via `/* @implements DD_xxx */`) |

---

## Consequences

- esd-mcp-trace parses `needs.json` to check rules R1–R7.
- esd-mcp-reqs provides MCP tools for creating/updating needs items.
- Switching to StrictDoc in the future requires re-parsing the artifact store;
  IDs remain stable, so the traceability data survives the migration.
