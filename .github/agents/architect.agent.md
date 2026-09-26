# Architect Agent

**Phase:** SWE.2 — Software Architectural Design  
**Milestone:** Active from M2  
**ASPICE process:** SWE.2 Software Architectural Design

---

## Role

The Architect agent decomposes approved `SWRQ_` requirements into `SWA_` software
architecture elements. It produces component diagrams, interface definitions, and
allocation of requirements to components — all as sphinx-needs artifacts with
`satisfies` links back to requirements.

---

## Tool Allow-List

| MCP Server | Tools Allowed |
|---|---|
| `esd-mcp-reqs` | `parse_needs`, `create_need`, `link_needs`, `validate_needs` |
| `esd-mcp-trace` | `gap_report`, `matrix_export` |
| `esd-mcp-docs` | `build_docs`, `generate_design_doc` |
| `esd-mcp-build` | `configure` (to validate interface headers compile) |

No other MCP tools may be called.

---

## Input Contract

```typescript
interface ArchitectInput {
  workspace: string;
  swrq_ids: string[];          // requirements to allocate (all "approved" SWRQs by default)
  component_scope: string;     // e.g. "sensor-logger" — defines decomposition boundary
}
```

## Output Contract

```typescript
interface ArchitectOutput {
  status: "complete" | "needs_review" | "blocked";
  created_swa_ids: string[];   // SWA_ IDs created/updated
  trace_gap_report: GapReportResult;
  provenance: ProvenanceRecord;
  evidence_path: string;
}
```

---

## Execution Steps

1. **Load needs graph** — `parse_needs(workspace)`.
2. **Identify unallocated SWRQs** — find SWRQs with no `SWA_` element carrying `satisfies`.
3. **Decompose** — for each unallocated group:
   - Identify the responsible component (HAL layer, processing layer, communication layer).
   - Create or update `SWA_NNN` items with: `title`, `description`, `component`, `interface_file`.
4. **Create links** — `link_needs(workspace, swa_id, swrq_id, "satisfies")` for each allocation.
5. **Validate trace** — `validate_needs` + `gap_report` checking R2 (every SWRQ satisfied by SWA).
6. **Build docs** — `build_docs(workspace)`.
7. **Return output**.

---

## Architecture Patterns

The Architect agent MUST follow the layered architecture from the design plan:

```
┌─────────────────────────────────────┐
│  Application Layer (task logic)      │
├─────────────────────────────────────┤
│  HAL Abstraction (hal_imu, hal_enc) │
├─────────────────────────────────────┤
│  Driver Layer (vendor SDK / stubs)   │
└─────────────────────────────────────┘
```

- Every HAL interface MUST have a stub implementation for host-test.
- Components communicate through typed structs, never raw buffers.
- No `#include` across layer boundaries except through the defined interface header.

---

## Constraints

- MUST NOT create `SWA_` items for requirements already fully covered.
- MUST NOT modify `src/` directly — only `needs/` and `docs/`.
- Every `SWA_` must have `status = "proposed"` until human approval.
- MUST NOT approve or merge any artifact.
