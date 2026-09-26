# eval — EmbedBench-lite Evaluation Harness

EmbedBench-lite measures the quality of ESD AI agents across a fixed task set.
It runs on every prompt/skill/model change and blocks merges on score regression.

Full implementation begins in **M2** (January 2027).

## Task set (30 tasks planned for M2)

Tasks are organised by phase:
- **SWE.1** (5 tasks): requirement extraction from datasheet fragments
- **SWE.2** (4 tasks): architecture allocation from requirement sets
- **SWE.3** (4 tasks): detailed design generation
- **SWE.4 coding** (8 tasks): code generation + MISRA compliance
- **SWE.4 unit test** (5 tasks): test generation with coverage targets
- **SWE.6** (4 tasks): qualification test generation

## Scoring

Each task is scored 0–1 on:
- **Gate pass rate** (agent passes gates on first or later iteration)
- **Retry count** (fewer retries = higher score)
- **Provenance completeness** (all required fields present)
- **Trace correctness** (links to correct requirement IDs)

## Running

```bash
cd eval
python -m eval.runner --tasks tasks/ --workspace /path/to/project --report out/report.json
```

## CI gate

A score regression of > 2% on any task category blocks the PR.
