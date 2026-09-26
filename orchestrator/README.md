# orchestrator — LangGraph batch/CI flows

This package contains LangGraph-based orchestration flows for batch and CI
use-cases, such as:

- **Requirement-change cascade**: requirement changed → update architecture → update design → regenerate code → run tests → open PR
- **Nightly qualification run**: run all /qtest scenarios → collect evidence → open report PR

Full implementation begins in **M3** (March 2027).

## Architecture

Each flow is a `StateGraph` with:
- Agent nodes (one per phase: SWE.1–SWE.6)
- Gate nodes (one per gate G1–G7, calling MCP tools via subprocess)
- **Human interrupt nodes** before any baseline change (required by design principle P5)

## Usage (M3+)

```bash
python -m orchestrator.flows.requirement_cascade \
  --workspace /path/to/project \
  --changed-req SWRQ_010
```
