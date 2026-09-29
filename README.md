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

All nine agents are runnable from the portal's agent picker and from the VS Code
extension's chat participant. R5–R7 stay unenforceable on the reference project
until it grows `IT_`/`QT_` need items; see `docs/eval/gate-status-M1-M3.md`.

---

## Quick Start

```bash
# Prerequisites: Node 20+, pnpm, Docker
git clone https://github.com/your-org/esd-ai.git
cd esd-ai
pnpm install
pnpm build
```

Or run the browser portal without a local toolchain — see
[ESD AI Web](#esd-ai-web):

```bash
cp .env.example .env            # then set ESD_MCP_TOKEN
docker compose up -d --wait     # http://127.0.0.1:3000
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

### Verification gates

Gates run through the same MCP tools in the IDE and in CI. The toolchain image
carries the deterministic tools and the gate pipeline CLI:

```bash
docker build -f toolchain/Dockerfile --target ceedling -t esd-ai-toolchain:ci .

docker run --rm -v "$PWD/examples/esp32-sensor-logger:/workspace" -w /workspace   esd-ai-toolchain:ci sh -c   'ceedling gcov:all >/dev/null && esd-pipeline run --workspace /workspace      --profile M3 --gates G1 G3 G4 G5 G7'
```

A gate subset that passes is reported as `partial`, never `pass` — only a
complete milestone profile can pass.

### Evaluation harness

```bash
python -m eval.runner run --suite all --save --check-baseline
```

30 tasks across SWE.1–SWE.3, the M1 gates and the M2 web product, each driving the
real MCP tools. A >2% score regression in any suite blocks the merge. See
[eval/README.md](eval/README.md).

### ESD AI Web

```bash
cp .env.example .env            # then set ESD_MCP_TOKEN (see the file)
docker compose up -d --wait     # open http://127.0.0.1:3000
```

Two services. `mcp` holds the toolchain and serves the same MCP tools over
authenticated HTTP; `esd-ai-web` is the Theia portal and ships no compilers of
its own. The portal reaches the gateway only across the compose network with a
bearer token — port 8090 is never published to the host, and requests without
the token get 401, requests from an unexpected origin 403.

Both services mount the project from `ESD_PROJECT` at `/projects/workspace`,
the same path in each, because the workbench sends the workspace path it sees
to the gateway. The gateway mounts it read-write (gates write `build/` and
`evidence/`); the portal read-only.

*Run M1 gates* needs no preparation: G3 runs the unit tests under instrumentation
(`ceedling gcov:all`), so the one run produces both the JUnit report G3 reads and
the coverage data G4 needs. Set `G3.coverage` to `false` in `.esd-ai.json` for the
cheaper uninstrumented run when G4 is not in the profile.

Both containers run as uid 1000. A `build/` directory left behind by an earlier
`docker run` as root, or configured at a different mount path, will block the
gateway with permission or stale-`CMakeCache.txt` errors; remove it and rerun:

```bash
docker run --rm -v "$PWD/examples/esp32-sensor-logger:/w" alpine rm -rf /w/build
```

*Generate and verify proposal* additionally needs `OPENAI_API_KEY` and the
opt-in overlay, because verification runs each staged proposal in a throwaway
toolchain container that the gateway starts through the host Docker daemon:

```bash
docker build -f toolchain/Dockerfile --target ceedling -t esd-ai-toolchain:0.1.0 .
ESD_PROJECT_ABS=$PWD/examples/esp32-sensor-logger \
  docker compose -f docker-compose.yml -f docker-compose.proposals.yml up -d --wait
```

That overlay mounts the Docker socket, which grants the gateway everything the
host daemon can do. It is deliberately separate from the default stack; leave it
off unless you would already trust that machine with `docker run`.

### AI capabilities in the portal

The ESD AI panel exposes four ways to put a model to work. All of them end in the
same staged-proposal flow: nothing is written to the workspace, the deterministic
gates run over a copy, and a human approves or discards the result.

**1. Phase proposals.** Pick a development phase and describe the change. Each
phase may only write its own artifacts, enforced server-side by `PHASE_PATHS` in
`esd_mcp_pipeline/proposals.py`:

| Phase | Writes | Verified by |
|---|---|---|
| `swrq` SWE.1 | `needs/software_requirements.rst` | G7 |
| `swa` SWE.2 | `needs/architecture.rst` | G7 |
| `design` SWE.3 | `needs/design.rst`, `src/**.h` | G5, G7 |
| `code` SWE.4 | `src/` | G1, G2 |
| `unittest` SWE.4 | `tests/unit/` | G1, G3, G4 |
| `itest` SWE.5 | `tests/integration/`, `needs/integration_tests.rst` | G1, G7 |
| `qtest` SWE.6 | `tests/qualification/`, `needs/qualification_tests.rst` | G7 |

`tests/integration/scenarios/` is never writable by a model: `esd_mcp_sim`
executes those scripts, so a model that could write one would gain code execution
on the gate runner.

**2. Read-only review.** Reviews the workspace against the coding guidelines, the
design it claims to implement, and MISRA. It stages nothing and runs no gate, so
it holds no lock. Findings are advisory — they are not a gate verdict.

**3. Agents.** Runs one of the nine agents from `AGENT_DEFINITIONS`. The agent's
own definition supplies its phase, its retry budget and its tool allow-list, and
`assertToolAllowed` refuses any tool outside that list — including when the tool
name comes from model output. An agent that exhausts its budget reports
`escalated` with the unresolved gates named, never a pass.

**4. Evidence-seeded assistance.** Runs a deterministic tool first and gives the
model its real output, so the proposal addresses measured findings instead of
guessed ones:

| Task | Evidence from | Writes |
|---|---|---|
| Repair MISRA findings | `analyze__misra_check` | `code` |
| Cover untested branches | `coverage__report` | `unittest` |
| Repair traceability gaps | `trace__gap_report` | phase you pick |
| Extract requirements from a document | `reqs__parse_needs` | `swrq` |

Their prompts explicitly forbid the shortcuts a model reaches for first: adding a
MISRA suppression, lowering a coverage threshold, weakening an existing test, or
inventing a requirement to make a link resolve.

**Theia AI integration.** The gateway is registered with Theia's own AI framework
(`@theia/ai-mcp`) from the **backend**, so all 30 ESD tools are callable from
Theia's AI chat. Registration is deliberately not done through the
`ai-features.mcp.mcpServers` preference: a preference is frontend state and would
put the bearer token in the browser. Theia's AI chat still needs a language model
provider configured before it can be used.

---

### OpenAI agent configuration

The web and Theia agent path uses the OpenAI Responses API. Set `OPENAI_API_KEY`
in the server environment (or copy `.env.example` to `.env` for Docker Compose);
the key is never sent to the browser or stored in the repository. `OPENAI_MODEL`
defaults to `gpt-6-astra`, and `OPENAI_BASE_URL` defaults to
`https://api.openai.com/v1`.

---

## Reference Project

`examples/esp32-sensor-logger` — ESP32 firmware reading IMU, encoder and
battery data, producing validated packets, with a Linux-side diagnostics
service. Used as the concrete target for all phase agents.

---

## Milestones

| Milestone | Period | Goal | Status |
|---|---|---|---|
| M0 Foundation | Oct 2026 | Repo + toolchain + ESP32 example + CI | complete |
| M1 MVP Coding Agent | Nov–Dec 2026 | v0.1 on Open VSX | gates green; VSIX built — [publication pending](docs/release/v0.1.0.md) |
| M2 Web + Eval | Jan–Feb 2027 | ESD AI Web via docker compose | complete |
| M3 SWE.1–3 | Mar–Apr 2027 | Trace rules R1–R4 in CI | complete — enforced, 0 violations |
| M4 SWE.5–6 | May–Jun 2027 | v0.5, full V-model demo | not started (needs `IT_`/`QT_` items, Renode/QEMU) |
| M5 Products + Hardening | Jul–Sep 2027 | v1.0 release | not started |

Measured gate results, defects found and reproduction commands:
[docs/eval/gate-status-M1-M3.md](docs/eval/gate-status-M1-M3.md).

---

## License

Apache-2.0 — see [LICENSE](LICENSE) *(decision D1 pending)*

---

## Contributing

See [AGENTS.md](AGENTS.md) for agent rules and [CONTRIBUTING.md](CONTRIBUTING.md) for development guidelines.
Conventional commits required; every PR must include gate evidence.
