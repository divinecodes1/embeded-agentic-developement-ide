# ADR-004: Verification Gate Pipeline Design

**Date:** 2026-09-26
**Status:** Accepted
**Author:** Dhruvi Vaishnav

---

## Context

Every AI-generated artifact must pass automated checks before human review.
The pipeline must run identically in the IDE (fast) and in CI (full), and
results must be stored as evidence for traceability.

---

## Decision

Seven sequential gates (G1–G7):

| Gate | Check | Tool | Evidence format |
|---|---|---|---|
| G1 | Build | CMake + GCC/Clang | exit code, size report |
| G2 | Static analysis | clang-tidy + cppcheck MISRA | SARIF |
| G3 | Unit tests | Ceedling / GoogleTest | JUnit XML |
| G4 | Coverage | gcovr | JSON (line, branch, MC/DC) |
| G5 | Design consistency | Frama-C / CBMC | WP proof log (from M3) |
| G6 | Simulation tests | Renode / QEMU | JUnit XML (from M4) |
| G7 | Trace completeness | esd-mcp-trace | Violation report |

Thresholds (configurable per profile, defaults):
- Statement coverage ≥ 90%
- Branch coverage ≥ 80%
- MC/DC reported (no threshold in M1; threshold added in M4)

A gate failure halts the pipeline. The agent reads structured findings,
repairs the artifact, and retries (max 5 times). On repeated failure the
agent opens a PR with the failure evidence for human resolution.

Gates G1–G4 are available from M1. G5 from M3. G6–G7 from M4.

---

## Consequences

- MCP tool results contain `status`, `summary`, `evidence_path`.
- Evidence files (SARIF, JUnit, gcovr JSON, provenance JSONL) are committed
  alongside the change in an `evidence/` directory.
- CI runs the full gate set; IDE runs a configurable subset (default: G1–G4).
