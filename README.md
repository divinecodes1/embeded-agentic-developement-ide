# ESD AI — Embedded Software Development AI

> **"The model proposes, the deterministic toolchain decides."**

ESD AI provides AI agents for embedded software development across the
[ASPICE](https://www.automotivespice.com/) software V-model (SWE.1–SWE.6).
Every artifact an agent generates must pass automated verification gates before
a human reviews and baselines it.

---

## Products

| Product | Description |
|---|---|
| **ESD AI for VS Code** | VS Code extension (VS Code Marketplace / Open VSX) |
| **ESD AI Desktop** | Branded desktop IDE (Eclipse Theia + Electron) |
| **ESD AI Web** | Browser-based IDE (Eclipse Theia, Kubernetes) |

All three share one core — only packaging differs.

---

## Key Features (v1.0 target)

- **Phase agents** for SWE.1–SWE.6 with tool allow-lists and gate requirements
- **Bidirectional traceability**: requirement → architecture → design → code → test → result
- **Verification gates**: build, MISRA static analysis, unit tests, MC/DC coverage, simulation, trace completeness
- **MCP-first tool layer** — compatible with VS Code, Theia, Claude Code, Cline
- **Human-in-the-loop** — agents open PRs, humans approve baselines
- **Full provenance** — every agent action logged with model, prompt ID, tool versions
- **Local/on-prem model** option for confidential code

---

## V-Model Agent Map

| Phase | Agent command | Gate |
|---|---|---|
| SWE.1 Requirements | `/swrq` | Schema valid, quality lint, upward links |
| SWE.2 Architecture | `/swa` | Every SWRQ allocated, interfaces consistent |
| SWE.3 Detailed Design | `/design` | Design↔code match, contract proofs |
| SWE.4 Coding | `/code`, `/review` | Builds, 0 new MISRA findings |
| SWE.4 Unit Test | `/unittest` | Tests pass, ≥90% statement, ≥80% branch + MC/DC |
| SWE.5 Integration Test | `/itest` | All interfaces tested in simulation |
| SWE.6 Qualification Test | `/qtest` | Every SWRQ has a passing test result |
| Cross-cutting | `/trace` | Zero orphans/gaps (R1–R7) |

---

## Quick Start

```bash
# Prerequisites: Node 20+, pnpm, Docker
git clone https://github.com/your-org/esd-ai.git
cd esd-ai
pnpm install
pnpm build
```

See [docs/design/](docs/design/) for the full design plan and
[docs/adr/](docs/adr/) for architecture decisions.

---

## Repository Structure

```
esd-ai/
├── packages/
│   ├── core/            @esd-ai/core — shared types, models, no IDE deps
│   ├── vscode-ext/      ESD AI for VS Code
│   ├── theia-ext/       @esd-ai/theia
│   ├── app-electron/    ESD AI Desktop
│   └── app-browser/     ESD AI Web
├── mcp-servers/         9 MCP tool servers (Python)
├── orchestrator/        LangGraph batch/CI flows
├── eval/                EmbedBench-lite evaluation harness
├── toolchain/           esd-ai-toolchain Docker image
├── deploy/              Helm chart, Keycloak config
├── examples/
│   └── esp32-sensor-logger/   Reference project
└── docs/
    ├── adr/             Architecture Decision Records
    ├── design/          Design plans
    ├── eval/            Evaluation reports
    └── safety/          Tool classification, process mapping
```

---

## Development

```bash
pnpm build       # build all packages
pnpm lint        # lint all packages
pnpm test        # run all tests
pnpm typecheck   # TypeScript type check
```

---

## Reference Project

`examples/esp32-sensor-logger` — ESP32 firmware reading IMU, encoder and
battery data, producing validated packets, with a Linux-side diagnostics
service. Used as the concrete target for all phase agents.

---

## Milestones

| Milestone | Period | Goal |
|---|---|---|
| M0 Foundation | Oct 2026 | Repo + toolchain + ESP32 example + CI |
| M1 MVP Coding Agent | Nov–Dec 2026 | v0.1 on Open VSX |
| M2 Web + Eval | Jan–Feb 2027 | ESD AI Web via docker compose |
| M3 SWE.1–3 | Mar–Apr 2027 | Trace rules R1–R4 in CI |
| M4 SWE.5–6 | May–Jun 2027 | v0.5, full V-model demo |
| M5 Products + Hardening | Jul–Sep 2027 | v1.0 release |

---

## License

Apache-2.0 — see [LICENSE](LICENSE) *(decision D1 pending)*

---

## Contributing

See [AGENTS.md](AGENTS.md) for agent rules and [CONTRIBUTING.md](CONTRIBUTING.md) for development guidelines.
Conventional commits required; every PR must include gate evidence.
