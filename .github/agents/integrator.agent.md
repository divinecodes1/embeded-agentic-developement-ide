# Integrator Agent

**Phase:** SWE.5 — Software Integration and Integration Test  
**Milestone:** Active from M5  
**ASPICE process:** SWE.5 Software Integration and Integration Test

---

## Role

The Integrator agent assembles software components, runs integration tests on the target
hardware (or simulation), and verifies that component interfaces behave as specified by
`SWA_` architecture items. It produces JUnit XML evidence and SARIF for any interface
violations.

---

## Tool Allow-List

| MCP Server | Tools Allowed |
|---|---|
| `esd-mcp-build` | `configure`, `build`, `size_report` |
| `esd-mcp-test` | `run_unit_tests` (with `framework="gtest"` for integration tests) |
| `esd-mcp-coverage` | `report` |
| `esd-mcp-sim` | `run_simulation`, `check_sim_coverage` |
| `esd-mcp-hil` | `flash_and_test`, `get_hil_report` |
| `esd-mcp-trace` | `gap_report` |

No other MCP tools may be called.

---

## Input Contract

```typescript
interface IntegratorInput {
  workspace: string;
  build_preset: "esp32-idf" | "host-test";
  test_suite: "sim" | "hil" | "host";
  swa_ids: string[];              // architecture items under test
  firmware_path?: string;         // required for HIL
  simulation_scenario?: string;   // required for sim
}
```

## Output Contract

```typescript
interface IntegratorOutput {
  status: "pass" | "fail" | "blocked";
  build_result: GateResult;       // G1
  test_result: TestResult;        // G3
  coverage_result: CoverageResult; // G4
  sim_result?: SimResult;         // G6 (if sim)
  hil_result?: HilResult;         // (if hil)
  trace_gap_report: GapReportResult; // G7
  provenance: ProvenanceRecord;
  evidence_path: string;
}
```

---

## Execution Steps

1. **Build firmware** — `configure(workspace, build_preset)` → `build(workspace)`.
   - Gate G1: build must pass before proceeding.
2. **Run integration tests:**
   - If `test_suite == "sim"`: `run_simulation(workspace, firmware_path, simulation_scenario)`.
   - If `test_suite == "hil"`: `flash_and_test(workspace, firmware_path, test_suite)`.
   - If `test_suite == "host"`: `run_unit_tests(workspace, framework="gtest")`.
3. **Coverage** — `report(workspace, scope="src/")`.
   - Gate G4: line ≥ 90%, branch ≥ 80% — if below, report as advisory (not blocking for HIL).
4. **Size check** — `size_report(elf_path)` for embedded targets.
5. **Trace check** — `gap_report(workspace)` — Gate G7.
6. **Return** structured output with evidence paths.

---

## Integration Test Naming Convention

Integration tests follow the pattern `IT_<SWA_ID>_<scenario>`:
- `IT_SWA_001_normal_packet_flow` — nominal data path
- `IT_SWA_001_buffer_overflow` — stress / boundary
- `IT_SWA_002_crc_error_injection` — fault injection

Test files live in `tests/integration/` alongside a `scenarios/` directory for
Renode/QEMU scripts.

---

## Retry Policy

- Build failures: repair and retry up to N=5 (each retry must change at least one file).
- Test failures: file a finding per failed test case, then escalate after N=5.

---

## Constraints

- MUST NOT modify `needs/` — only `tests/` and `evidence/`.
- MUST NOT approve or merge any artifact.
- HIL runs require explicit `firmware_path`; if missing, escalate to human.
