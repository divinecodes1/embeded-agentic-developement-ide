# ESD AI for VS Code

AI agents for embedded software development across the ASPICE software V-model
(SWE.1–SWE.6). **The model proposes, the deterministic toolchain decides:** every
artifact an agent generates must pass automated verification gates before a human
reviews and baselines it.

## Commands

Use the `@esd` chat participant:

| Command | Phase | What it does |
|---|---|---|
| `/swrq` | SWE.1 | Extract or refine software requirements |
| `/swa` | SWE.2 | Propose or review software architecture |
| `/design` | SWE.3 | Generate or refine detailed design |
| `/code` | SWE.4 | Generate or fix C code against the design |
| `/review` | SWE.4 | Review code against guidelines and gates |
| `/unittest` | SWE.4 | Generate or fix unit tests with coverage |
| `/itest` | SWE.5 | Generate integration test scenarios |
| `/qtest` | SWE.6 | Generate qualification tests |
| `/trace` | cross | Run a trace audit and show the gap report |
| `/gates` | cross | Show the current gate status for this workspace |

## Verification gates

| Gate | Check |
|---|---|
| G1 | Build (CMake + GCC/Clang), zero warnings |
| G2 | Static analysis (clang-tidy + cppcheck MISRA), no new findings vs an approved baseline |
| G3 | Unit tests pass with fresh JUnit evidence |
| G4 | Coverage: statement ≥ 90%, branch ≥ 80% |
| G5 | Design ↔ code consistency, CBMC contract proofs |
| G6 | Simulation tests (Renode/QEMU) |
| G7 | Trace completeness, rules R1–R7 |

## How changes are applied

An agent never writes to your working tree directly. It stages a proposal, the
gates run against it in an isolated container, and you review a diff before
anything is applied. Agents cannot approve, merge or baseline an artifact.

## Requirements

- Python 3.12+ with the `esd-mcp-*` servers available (bundled, or set
  `esd-ai.mcpServersPath`)
- Docker, for verifying staged proposals in the toolchain image
- A trusted VS Code workspace — the extension refuses to run tools otherwise

## Settings

| Setting | Default | Meaning |
|---|---|---|
| `esd-ai.mcpServersPath` | `""` | Path to the `mcp-servers` directory (auto-detected when empty) |
| `esd-ai.coverageThresholds.line` | `90` | Minimum statement coverage (G4) |
| `esd-ai.coverageThresholds.branch` | `80` | Minimum branch coverage (G4) |
| `esd-ai.maxRetries` | `5` | Gate-repair iterations before escalating to a human |

## License

Apache-2.0
