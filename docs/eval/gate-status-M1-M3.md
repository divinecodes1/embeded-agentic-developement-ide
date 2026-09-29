# Gate and milestone status — M1, M2, M3

**Date:** 2026-09-29
**Scope:** milestones M1–M3 of `ESD_AI_Design_Plan_v0.1.txt`
**Reference project:** `examples/esp32-sensor-logger`
**Environment:** `esd-ai-toolchain:ci` — GCC 14.2.0, cppcheck 2.13.0, Ceedling 1.1.9,
gcovr 8.2, CBMC 5.95.1, CMake 3.28.3, Ninja 1.11.1

This document records what was measured, not what was intended. Every number
below came from running the tool, and the commands to reproduce each one are at
the end.

---

## Verdict

| Milestone | Exit criterion | Status |
|---|---|---|
| **M1** | v0.1 on Open VSX + demo video | **Engineering complete; publication is a human action.** VSIX built and smoke-tested; tag, publish and video outstanding |
| **M2** | ESD AI Web runs via docker compose; eval report published | **Met.** Web serves HTTP 200; 30-task eval scored and reported; regression gate blocking in CI |
| **M3** | Trace rules R1–R4 enforced in CI | **Met.** `gap_report(R1–R4)` is a blocking CI job over the full graph, 0 violations |

---

## Gate results on the reference project

Produced by `esd-pipeline run --profile M3 --gates G1 G3 G4 G5 G7`, executed
inside the toolchain container.

Two runs were recorded, and both evidence files are kept:

| Run | Gates | Status | Evidence |
|---|---|---|---|
| Subset | G1 G3 G4 G5 G7 | `partial` — all five passed | `evidence/pipeline-4691fa4f701a40b3960863e9ea286c34.json` |
| Complete M3 | G1 G2 G3 G4 G5 G7 | `fail` — G2 has 30 findings and no approved baseline | `evidence/pipeline-2ab7d42f4a784b0eb2d9951bed0c2f39.json` |

`evidence/pipeline-latest.json` holds the **complete-profile** run, so it reads
`fail`. That is the accurate current state of the full M3 profile: it cannot pass
until a human approves the MISRA baseline. The subset run below is what shows the
other five gates are genuinely green.

| Gate | Status | Measurement |
|---|---|---|
| **G1** Build | pass | Host build clean under `-Wall -Wextra -Werror`, 1697 ms |
| **G2** Static analysis | **reports only** | 30 MISRA findings, 0 suppressed-noise; needs an approved baseline |
| **G3** Unit tests | pass | 50 passed, 0 failed, 1 fresh JUnit report |
| **G4** Coverage | pass | line **100.00%** (min 90%), branch **89.29%** (min 80%) |
| **G5** Contract proofs | pass | 3 CBMC harnesses, **870 checks**, 0 failures |
| **G7** Traceability | pass | 44 needs, R1–R4 enforced, **0 violations** |

Integration tests: 1 ctest scenario (`IT_SWA_004_packet_pipeline`) passes.

### Why the pipeline reports `partial`, not `pass`

The run above requested a *subset* of the M3 profile (G2 excluded). `run_pipeline`
deliberately refuses to call a subset `pass`:

```python
complete = set(active) == set(PROFILES[profile])
status = "pass" if passed and complete else ("partial" if passed else "fail")
```

`partial` means "every gate I ran passed, but this was not the complete profile."
That is the intended, honest outcome and it is covered by
`tests/test_pipeline_and_proposals.py::test_pipeline_subset_is_partial_never_complete`.
The profile reaches `pass` once G2 has an approved baseline.

**Consequence for automation:** the CLI exits non-zero on `partial`
(`SystemExit(0 if result.status == "pass" else 1)`), so a subset run exits 1 even
when every requested gate passed. Do not wire `esd-pipeline run --gates <subset>`
into CI expecting exit 0 — read `evidence/pipeline-latest.json` and check the
individual gate verdicts instead. The `c-gates` and `trace-check` CI jobs call the
MCP tools directly for exactly this reason.

---

## Gate G2 — what remains, and why a human must do it

G2's criterion is *no new findings versus an approved baseline*. That is only
meaningful once a human has signed the baseline, and nothing in this repository
may sign one on a human's behalf (AGENTS.md rule 2; ADR-005).

**Prepared for review:** `examples/esp32-sensor-logger/evidence/misra-baseline-candidate.json`
— 30 findings with computed `esd/v1` fingerprints, `decision: null`,
`reviewer: null`, `commitSha: null`. The analyzer **refuses** this file in that
state, verified:

```
_baseline(...) -> ValueError: Baseline must identify its human reviewer, approval and commit
```

**Findings by rule:**

| Rule | Count | Nature |
|---|---:|---|
| `misra-c2012-15.5` | 16 | Advisory — single point of exit. Conflicts with the project's own guideline to validate parameters at the top and return early |
| `misra-c2012-10.8` | 7 | Required — cast of a composite expression to a wider type, in the serialisation code |
| `misra-c2012-8.7` | 3 | Advisory — could have internal linkage. False positive: these are public API declared in headers |
| `misra-c2012-17.7` | 1 | Required — unused return value (`hal_imu_stub.c`) |
| `misra-c2012-8.4` | 1 | Required — no visible declaration for `app_main` (defined by ESP-IDF) |
| `misra-c2012-8.9` | 1 | Advisory — object could be block-scoped (`main.c`) |
| `misra-c2012-13.3` | 1 | Advisory — increment combined with another operator (`main.c`) |

**To make G2 blocking:** review the findings, delete the ones you do not accept,
set `decision: "approved"`, `reviewer` to your name and `commitSha` to the
reviewed commit, then save the file as `evidence/misra-baseline.json`. The
`misra-check` CI job detects that filename and switches from reporting to
enforcing automatically — no workflow edit needed.

### Suppressed checkers, and why

`.esd-ai.json` declares four cppcheck suppressions. These report the *analyzer's*
configuration, not defects in the code, and baselining them would mean a human
signing off on noise that churns whenever the sysroot changes.

| Checker | Rationale |
|---|---|
| `missingIncludeSystem` | cppcheck cannot see the host C library headers (`<stdint.h>`, `<stdbool.h>`…). cppcheck's own documentation states it does not need them for correct results |
| `missingInclude` | `src/main/main.c` includes ESP-IDF and FreeRTOS headers that are absent from the host analysis sysroot |
| `unusedFunction` | Each flagged function is public API declared in a header and exercised by unit tests; cppcheck sees no consumer because the firmware entry point is outside the host analysis set |
| `checkersReport` | Informational summary of which checkers ran |

Suppressions are explicit, enumerated and reviewable in version control. They
went from 55 raw findings to 30 real ones.

---

## Traceability — M3 exit criterion

`gap_report` runs over the **complete** graph and is blocking in CI:

```
44 needs; 0 violations; checked R1, R2, R3, R4
rules NOT enforced: R5, R6, R7
```

The tool reports which rules it did and did not evaluate, so a green gate can
never be mistaken for full R1–R7 coverage.

**R5–R7 are not enforced, and cannot be yet.** The reference project has no `IT_`
or `QT_` need items at all — only generic `test_case::` items — and no
`evidence/qualification-*.xml`. R6 requires a qualification case with passing
JUnit evidence, so it would fail by construction. That is M4 scope.

---

## Evaluation harness — M2 exit criterion

30 versioned tasks, 15 oracles, all driving the real MCP tool implementations
against scratch workspaces.

| Suite | Cases | Score |
|---|---:|---:|
| SWE.1 | 5 | 1.0000 |
| SWE.2 | 7 | 1.0000 |
| SWE.3 | 6 | 1.0000 |
| M1-gates | 6 | 1.0000 |
| M2-web | 6 | 1.0000 |
| **Overall** | **30** | **1.0000** |

Report: [`embedbench-lite-report.md`](embedbench-lite-report.md). Baseline:
`eval/baseline.json`. The CI gate fails on a >2% drop in any suite, a >2% drop
overall, **or** a baseline suite that is no longer evaluated at all.

The previous harness could not regress: its 30 "tasks" asserted that each task
file contained a `version` field and a non-empty `expected` block, so it stayed
green regardless of server behaviour. That is now replaced.

---

## Web product — M2 exit criterion

`docker compose up` on `esd-ai-web:0.1.0` (408 MB):

```
HTTP 200 | bytes 419 | title: ESD AI Web | Theia app: true
uid=1000 user=node
touch /workspace/writetest -> Read-only file system
```

MCP over HTTP is authenticated and pinned: `tests/test_http_boundary.py` (5 tests)
and the `http_boundary` oracle both confirm 401 without credentials, 403 on a
foreign origin, 403 on a rebound host, and a health endpoint that leaks nothing.

**Not done:** real model-to-model comparison needs live endpoints and credentials.
`report.compare_models` records an unmeasured suite as `null` and excludes it from
the mean rather than substituting a zero, so the gap stays visible instead of
being papered over with mock scores.

---

## Defects found by running the gates for real

The gates had never executed successfully on the reference project, which was
hiding six code defects and five tooling defects.

### Code — `examples/esp32-sensor-logger`

| File | Defect | Authority |
|---|---|---|
| `src/ringbuf/ringbuf.c` | `ringbuf_full()` compared against `capacity`, not `capacity - 1`, so the buffer accepted one item beyond its documented limit. Two unit tests were failing | DD_007, `ringbuf.h`, `test_ringbuf.c` all specify capacity−1 |
| `src/ringbuf/ringbuf.c` | `ringbuf_init()` accepted a NULL handle and NULL backing store | DD_006 requires rejecting NULL storage |
| `src/ringbuf/ringbuf.c` | No memory barriers between payload and index publication — a real data race on Cortex-M | DD_007 step 5, DD_008 step 4 |
| `src/validation/validation.h` | `IMU_GYRO_RAW_MIN` was `INT16_MIN`, making the entire gyro range check dead code — no `int16_t` could ever fall outside it | DD_004 and SWA_005 specify ±32767 |
| `src/hal/stub/hal_battery_stub.c`, `hal_encoder_stub.c` | `NULL` used without `<stddef.h>`; the host build had never compiled | `-Werror` |
| `CMakeLists.txt` | `add_library(sensor_logger_host STATIC)` with no sources — a hard CMake generate-step error | CMake |

`validation.c`'s gyro upper bound is now a `_Static_assert` rather than a dead
comparison, so the build fails if the bound or the field width ever changes in a
way that makes the omitted check meaningful again.

### Tooling

| Component | Defect |
|---|---|
| `examples/.../project.yml` | Written for Ceedling 0.x while pinning 1.1.9: inline Ruby in `:plugins: :load_paths:`, a boolean `:use_test_preprocessor:`, the renamed `stdout_pretty_tests_report` plugin, and a `:tools:` block using 0.x `COLLECTION_PATHS_*` variables that no longer exist. Ceedling could not load the file at all |
| `examples/.../project.yml` | No JUnit reporter was enabled, so G3 had no machine-readable evidence and correctly refused to pass a run where all 50 tests succeeded |
| `.github/workflows/ci.yml` | Never installed `esd_mcp_common`, which all ten servers import — the Python job could not have passed. Also pinned Ceedling 0.32.0 against a project requiring 1.1.9, and hid build failures behind `|| true` |
| `esd-mcp-analyze` | Neither `misra_check` nor `check_contracts` could express include paths, so cppcheck and CBMC reported unresolved project headers as findings indistinguishable from real defects |
| `toolchain/Dockerfile` | Did not contain the gate pipeline, although `verify_proposal` runs `esd-pipeline` **inside this image** to verify staged proposals — the proposal flow could not have worked |

Each of these was a case where an artifact asserted a property that had never
been executed. That is the failure mode the gates exist to catch, and the reason
a passing subset is reported as `partial` rather than `pass`.

---

## Reproducing

```bash
# Toolchain image (includes cbmc and the gate pipeline CLI)
docker build -f toolchain/Dockerfile --target ceedling -t esd-ai-toolchain:ci .

# G1, G3, G4, G5, G7 end to end
docker run --rm -v "$PWD/examples/esp32-sensor-logger:/workspace" -w /workspace \
  esd-ai-toolchain:ci sh -c \
  'ceedling gcov:all >/dev/null && esd-pipeline run --workspace /workspace \
     --profile M3 --gates G1 G3 G4 G5 G7'

# G2 (reports only until a baseline is approved)
docker run --rm -v "$PWD/examples/esp32-sensor-logger:/w" -w /w esd-ai-toolchain:ci \
  python3 -c "import asyncio,json,pathlib;from esd_mcp_analyze.server import misra_check;\
cfg=json.load(open('.esd-ai.json'))['gates']['G2'];\
print(asyncio.run(misra_check(files=sorted(str(p.relative_to('.')) for p in pathlib.Path('src').rglob('*.c')),\
workspace='.',includes=cfg['includes'],suppress=cfg['suppress'])))"

# Trace rules R1-R4
python -c "import asyncio,json;from esd_mcp_trace.server import gap_report;\
print(asyncio.run(gap_report(workspace='examples/esp32-sensor-logger',rules=['R1','R2','R3','R4'])))"

# Evaluation harness with the regression gate
python -m eval.runner run --suite all --save --check-baseline

# Test suites
python -m pytest mcp-servers/ tests/ -q
node --test tests/test_core_gate_integrity.mjs tests/test_mcp_transport.mjs \
              tests/test_web_configuration.mjs tests/test_vsix_smoke.mjs

# Web product
docker compose up -d && docker compose ps && docker compose down
```
