# Changelog — ESD AI for VS Code

All notable changes to this extension are documented here. This project follows
[Semantic Versioning](https://semver.org/spec/v2.0.0.html) and
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [0.1.0] — 2026-09-29

First release. Milestone M1 (MVP coding agent + gates).

### Added

- **`@esd` chat participant** with ten commands: `/swrq`, `/swa`, `/design`,
  `/code`, `/review`, `/unittest`, `/itest`, `/qtest`, `/trace`, `/gates`.
- **Proposal workflow.** `/code`, `/unittest`, `/swrq`, `/swa` and `/design`
  generate a change set with the selected language model, stage it outside the
  working tree, run the verification gates against it in a network-less
  container, and present a diff. Nothing is written to your files until you
  accept it, and the apply step re-checks content hashes first.
- **Gate repair loop.** A failed gate feeds its structured findings back to the
  model for up to five attempts before escalating to a human.
- **Gate Dashboard** and **ESD AI Gates** sidebar view, showing G1–G7 status
  from `evidence/pipeline-latest.json`.
- **Trace Explorer**, reporting trace-rule violations and stating explicitly
  which rules were evaluated and which were not.
- **MCP client** with a bounded stdio transport: request timeouts, cancellation,
  a 16 MiB response cap, and failure propagation when a server dies.
- **Settings** for MCP server path, coverage thresholds and gate-repair retries.

### Security

- Tools refuse to run in an untrusted workspace.
- Proposal paths are restricted per phase; HAL interface headers, workflows and
  any path outside the workspace are rejected.
- Agents cannot create, assign or overwrite an approval, and cannot baseline or
  merge an artifact.

### Known limitations

- Gate **G2** (MISRA) reports findings but is not blocking until a human
  approves `evidence/misra-baseline.json`. See
  [`docs/eval/gate-status-M1-M3.md`](../../docs/eval/gate-status-M1-M3.md).
- Gate **G6** (simulation) has a host scenario only; Renode/QEMU backends and
  hardware-in-the-loop arrive in M4, along with trace rules R5–R7.
- The orchestrator's LangGraph batch flows are not implemented yet (M3+).

[0.1.0]: https://github.com/your-org/esd-ai/releases/tag/v0.1.0
