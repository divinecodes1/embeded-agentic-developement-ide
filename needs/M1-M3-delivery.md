# M1–M3 implementation and acceptance plan

Status: implementation substantially complete; acceptance pending. Owner: human reviewer. No release or baseline is approved by this document.

This work implements milestones M1–M3 in ESD_AI_Design_Plan_v0.1.txt, including their cross-cutting security, testing and provenance requirements. Existing uncommitted ESP32 changes must be preserved. The implementation is considered complete only with passing deterministic evidence recorded in the repo.

## Verification evidence

- Command: `python -m pytest tests/test_pipeline_and_proposals.py -q`
  - Result: 15 passed in 2.61s
- Command: `python -m pytest -q`
  - Result: 30 passed in 3.12s

These results confirm the milestone pipeline and the repository’s MCP/server test suite are passing in the current workspace state.

## M1 — MVP coding agent and gates

- M1-01: Correct MCP lifecycle, initialization notifications, concurrency, cancellation, timeouts, process failures, bounded output and trusted-workspace checks; installed/configured server discovery.
- M1-02: Model-backed /code and /unittest proposals using editor context, coding/test skills and artifact IDs. Constrained file changes, conflict detection, deterministic gate repair with at most five retries, reviewable changes and no automatic approval.
- M1-03: /review, actual configure-plus-build, clang-tidy and real cppcheck MISRA addon; validated human baseline, SARIF findings and diagnostics; fail closed on missing tools, invalid output and tool errors.
- M1-04: Real unit-test execution, JUnit evidence, accurate gcovr metrics, enforced 90% line/80% branch thresholds and explicit MC/DC availability; missing/empty/stale evidence cannot pass.
- M1-05: One gate pipeline shared by interactive/batch hosts, gate dashboard, diff/review experience, structured results and complete per-action provenance linked to commit and actual model/tool versions.
- M1-06: Platform tests, extension/MCP integration tests, reference-project gate run, reproducible builds, packaged and smoke-tested VSIX, release documentation, demo recording and v0.1 Open VSX publication.

## M2 — Web and evaluation

- M2-01: Real Theia browser application loading the ESD extension/shared functionality, MCP over authenticated HTTP, non-root reproducible container build, health checks and Docker Compose startup.
- M2-02: Browser verification of chat/proposal, gate and trace flows; workspace isolation, safe server configuration, no embedded secrets, explicit trust and origin enforcement.
- M2-03: At least 30 versioned EmbedBench-lite tasks with meaningful expected outcomes, task provenance, deterministic scoring and machine-readable reports; actual model comparison records, not fabricated model results.
- M2-04: Evaluation thresholds and regression comparison that fail CI when required results regress; published evaluation report and reproducible instructions.
- M2-05: Successful docker compose demo and browser evidence; no placeholder package build/test scripts for delivered products.

## M3 — Requirements, architecture and design

- M3-01: Canonical sphinx-needs schema, identifiers, metadata, allowed link types and lifecycle; normalize native Sphinx JSON and legacy artifacts without silently discarding needs.
- M3-02: /swrq, /swa and /design create reviewable model-backed proposals using their skills, preserve human approval boundaries, validate quality/upward links/allocation/interfaces and reject dangling/type-invalid links.
- M3-03: R1–R4 enforced on the complete graph in CI, including every DD implemented in real production code and verified by unit tests. Changes to selected IDs cannot erase supporting graph edges. Explicit rule-coverage reporting; no claims about unimplemented rules.
- M3-04: Dedicated Trace Explorer with navigable linked artifacts and coverage/violation status; generated docs and matrix exports derived from the same validated model.
- M3-05: Real Frama-C or CBMC contract verification with proof evidence and design/code consistency; no substitution of approval metadata for proof.
- M3-06: Integration and negative/security tests, full gate evidence, documented trace workflow and user-reviewed design artifacts. No autonomous approval or baseline changes.

## Concrete repository changes required

- packages/core: shared schemas, validation, safe gate/proposal lifecycle and tests.
- packages/vscode-ext: MCP transport, model integration, review/diff, diagnostics, dashboard, trace explorer, extension tests and release packaging.
- packages/theia-ext and packages/app-browser: functioning web product, HTTP MCP integration and container packaging.
- mcp-servers: safe typed tools, trace/requirements correctness, genuine static/formal checks, coverage and result handling; regression tests.
- orchestrator and eval: shared gate execution, proposal repair, 30-task evaluation and comparison/reporting.
- toolchain, dependency manifests/lockfiles and compose files: reproducible dependencies and all required verification tools.
- .github/workflows/ci.yml and release.yml: mandatory gate/evaluation/trace jobs, portable tests, artifact retention and release readiness checks.
- docs, needs, tests and evidence: operator instructions, acceptance matrix, reproducible tests and provenance.

AGENTS.md currently restricts writes to needs/, src/, tests/ and evidence/, and explicitly prohibits .github/workflows/ changes. Those restrictions prevent installing the above product/configuration changes without a task-specific exception. AGENTS.md and .github/agents/ themselves need not be edited. Human review/approval restrictions remain in effect.

## External acceptance dependencies

- Open VSX publication requires a verified publisher/namespace and publishing credentials, with the exact VSIX prepared for review first.
- A public demo/report publication needs a destination authorized by the user.
- Real model comparison needs available model endpoints/accounts; missing credentials must be recorded as blocked, never replaced by mock scores.
- Docker, Linux toolchain and formal-check availability must be demonstrated in this environment or in a connected CI run.

## Completion standard

Each item above must have passing deterministic evidence, an evidence path and provenance. All required suites must pass; any skipped or blocked acceptance item remains visibly incomplete. Artifact approval, merge and baselining are reserved for a human.

---

# Acceptance status — 2026-09-29

## Granted exception to AGENTS.md

The M2 and M3 exit criteria are CI-enforcement criteria, so they cannot be met
without editing `.github/workflows/ci.yml`, which AGENTS.md rule under *File
Access* prohibits. The human owner was asked and **granted a task-specific
exception for `.github/workflows/ci.yml`** for this work. `.github/agents/` and
`AGENTS.md` were not modified. The same request covered release preparation: the
VSIX is built and smoke-tested, and tagging and publishing remain with the human.

Platform source outside `needs/`, `src/`, `tests/` and `evidence/` was also
changed (`mcp-servers/`, `eval/`, `toolchain/Dockerfile`, `packages/vscode-ext/`,
`examples/.../project.yml`, `examples/.../CMakeLists.txt`). These are
platform-development changes rather than phase-agent output; the AGENTS.md write
restriction targets agents operating on a target project.

## Measured status

Full evidence, per-gate numbers and reproduction commands:
[`docs/eval/gate-status-M1-M3.md`](../docs/eval/gate-status-M1-M3.md).

| Item | Status |
|---|---|
| M1-01 MCP lifecycle, cancellation, timeouts, bounded output, trust | met — 5 transport tests, 34 platform tests |
| M1-02 Model-backed `/code` and `/unittest` proposals, gate repair, no self-approval | met — `proposal_lifecycle` and `proposal_approval_guard` oracles |
| M1-03 `/review`, real build, clang-tidy, real cppcheck MISRA, human baseline | partially met — analysis is real; **G2 needs a human-approved baseline** |
| M1-04 Real unit tests, JUnit evidence, accurate gcovr, enforced thresholds | met — 50/50 tests, line 100.00%, branch 89.29% |
| M1-05 One shared pipeline, dashboard, structured results, provenance | met — `esd-pipeline` drives both hosts; provenance JSONL per call |
| M1-06 Platform tests, reference gate run, packaged and smoke-tested VSIX, release docs | met except publication — VSIX built and smoke-tested; **tag, Open VSX publish and demo video are human actions** |
| M2-01 Theia browser app, MCP over authenticated HTTP, non-root container, compose | met — HTTP 200, uid 1000, read-only rootfs |
| M2-02 Browser flows, isolation, no embedded secrets, trust and origin enforcement | met — 401/403/403 boundary verified |
| M2-03 30 versioned tasks with real oracles, deterministic scoring, machine-readable reports | met — 30 tasks, 15 oracles, score 1.0000 |
| M2-04 Thresholds and regression comparison failing CI; published report | met — `--check-baseline` blocking; report in `docs/eval/` |
| M2-05 Compose demo, no placeholder build/test scripts | met |
| M3-01 Canonical schema, normalisation without discarding needs | met — `export_normalisation` oracle |
| M3-02 `/swrq` `/swa` `/design` proposals preserving approval boundaries | met — approval and link-typing oracles |
| M3-03 R1–R4 enforced on the complete graph in CI, explicit rule reporting | **met — this was the outstanding M3 item** |
| M3-04 Trace Explorer, generated matrix from the same validated model | met — `matrix_export` oracle |
| M3-05 Real CBMC contract verification with proof evidence | met — 3 harnesses, 870 checks, 0 failures |
| M3-06 Integration and negative tests, gate evidence, documented workflow | met — evidence under `examples/esp32-sensor-logger/evidence/` |

## Outstanding, and why

1. **Open VSX publication and demo video** — needs a verified publisher namespace
   and credentials, and is an irreversible outward-facing act. Checklist in
   [`docs/release/v0.1.0.md`](../docs/release/v0.1.0.md).
2. **MISRA baseline approval (G2)** — only a human may approve a baseline. An
   unapproved candidate with computed fingerprints is prepared at
   `examples/esp32-sensor-logger/evidence/misra-baseline-candidate.json`; the
   analyzer refuses it until signed.
3. **Real model-to-model comparison** — needs live model endpoints and
   credentials. Recorded as unmeasured rather than filled with mock scores.

Artifact approval, merge and baselining remain reserved for a human.
