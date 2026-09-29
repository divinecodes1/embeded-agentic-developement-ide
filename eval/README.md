# eval — EmbedBench-lite Evaluation Harness

EmbedBench-lite measures whether the ESD AI platform actually behaves the way
its artifacts claim. It runs on every prompt, skill, server or model change, and
a score regression blocks the merge.

**Status:** implemented (M2). 30 tasks, 15 oracles, currently scoring 1.0000.

## How a task is scored

A task file in `tasks/` is a *specification*. It never scores itself.

```json
{
  "id": "EVAL-M2-015",
  "suite": "SWE.3",
  "prompt": "Check that each detailed design item has a unit-test verification tag",
  "version": "1.0.0",
  "oracle": "deterministic-execution-v2",
  "expected": { "status": "pass", "rule": "R3",
                "assertions": ["missing @verifies tag is reported as R4"] },
  "check": {
    "oracle": "trace_rule",
    "spec": { "rules": ["R4"], "omit_unit_test": true,
              "expect_rules": ["R4"], "expect_item": "DD_001" }
  }
}
```

`check.oracle` names a function in [`oracles.py`](oracles.py). The runner builds
a scratch workspace, drives the **real MCP tool implementations** against it, and
records one assertion per observable outcome. A task's score is the fraction of
its assertions that hold; a task passes only at 1.0.

This matters: the earlier harness asserted that each task file had a `version`
and a non-empty `expected` block, so it stayed green no matter what the servers
did. Nothing here reads task metadata as evidence.

## Suites

| Suite | Cases | What the oracles exercise |
|---|---:|---|
| `SWE.1` | 5 | Requirement extraction, quality lint, R1 upward links, Sphinx export normalisation |
| `SWE.2` | 7 | Requirement→architecture allocation (R2), link typing, approval boundaries |
| `SWE.3` | 6 | Architecture→design refinement (R3), implementation and unit-test tags (R4), matrix export |
| `M1-gates` | 6 | Gates failing closed: build, MISRA baseline signature, fresh JUnit evidence, coverage thresholds, tool failure, workspace path jail |
| `M2-web` | 6 | HTTP gateway auth/origin/host, proposal staging, container configuration, model comparison, report provenance |

## Oracles

| Oracle | Asserts |
|---|---|
| `trace_rule` | A seeded graph defect produces exactly the expected trace rules, and the report states which rules it evaluated |
| `requirement_quality` | Ambiguous or non-SHALL requirements are flagged |
| `approval_boundary` | `create_need` cannot create an approved artifact; approved artifacts are immutable to agents |
| `link_typing` | Dangling and wrongly-typed links are refused |
| `export_normalisation` | A versioned Sphinx export normalises without losing identifiers, and a missing `current_version` errors rather than yielding an empty graph |
| `matrix_export` | The matrix derives from the same validated graph |
| `gate_fail_closed` | No gate reports `pass` when its tool did not really succeed |
| `workspace_boundary` | Paths escaping the workspace, and out-of-phase paths, are refused |
| `proposal_lifecycle` | Staging leaves the working tree untouched, records both content hashes, and refuses a stale source hash |
| `proposal_approval_guard` | A proposal can neither edit nor manufacture an approval |
| `http_boundary` | Unauthenticated, foreign-origin and rebound-host requests are rejected; health leaks nothing |
| `web_configuration` | The delivered web product is non-root, read-only, health-checked and ships no key |
| `model_comparison` | An unmeasured suite stays unmeasured instead of becoming a zero |
| `report_provenance` | Reports carry commit, timestamp and subject under evaluation |
| `tool_failure_is_not_pass` | A crashed, cancelled or timed-out tool call reads as `error`, never `pass` |

## Running

```bash
python -m eval.runner suites                          # list suites
python -m eval.runner run --suite all                 # run everything
python -m eval.runner run --suite SWE.1               # one suite
python -m eval.runner run --suite all --save          # write evidence + Markdown report
python -m eval.runner run --suite all --check-baseline # enforce the regression gate
python -m eval.runner baseline --write                # re-record the baseline
```

`--save` writes machine-readable evidence to `evidence/eval-<commit>.json` and a
human-readable report to `docs/eval/embedbench-lite-report.md`.

## CI regression gate

The `python` job runs `--check-baseline`, which fails the build when:

- any suite's mean score drops more than **2%** below `baseline.json`, or
- the overall score drops more than 2%, or
- a suite present in the baseline is **no longer evaluated at all** — losing
  coverage of a category is itself a regression.

Re-record the baseline only deliberately, in a commit that explains why:

```bash
python -m eval.runner baseline --write
```

## Comparing models

`report.compare_models` builds a per-suite table across evaluation records. A
suite a model was never evaluated on maps to `null` and is excluded from its
mean, because a fabricated zero is indistinguishable from a real failure. Model
comparison needs real endpoints and credentials; missing ones are recorded as
unmeasured, never substituted with mock scores.
