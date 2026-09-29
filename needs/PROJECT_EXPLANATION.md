# ESD AI — Detailed Project Explanation

**Embedded Software Development AI**  
**Repository snapshot:** `d7ca5fadea37d6827bc6674fc2fcec643ff21c34`  
**Prepared:** 29 September 2026  
**Document status:** Draft for human review; not an approved baseline.

This guide explains the project for developers, technical reviewers, and stakeholders. It describes the checked-out source and distinguishes implemented behavior from roadmap goals. Numerical results cited from existing reports are historical repository evidence, not new measurements made while writing this guide.

## Contents

1. [Purpose and problem](#1-purpose-and-problem)
2. [The central operating principle](#2-the-central-operating-principle)
3. [Products and users](#3-products-and-users)
4. [System architecture](#4-system-architecture)
5. [Repository map](#5-repository-map)
6. [Technology stack](#6-technology-stack)
7. [Phase agents and responsibilities](#7-phase-agents-and-responsibilities)
8. [Proposal generation and human review](#8-proposal-generation-and-human-review)
9. [Verification gates and profiles](#9-verification-gates-and-profiles)
10. [Requirements and traceability](#10-requirements-and-traceability)
11. [The MCP tool layer](#11-the-mcp-tool-layer)
12. [The ESP32 reference project](#12-the-esp32-reference-project)
13. [Data contracts and evidence](#13-data-contracts-and-evidence)
14. [Security and trust boundaries](#14-security-and-trust-boundaries)
15. [Running and developing the project](#15-running-and-developing-the-project)
16. [Testing and continuous integration](#16-testing-and-continuous-integration)
17. [Evaluation harness](#17-evaluation-harness)
18. [Current status and limitations](#18-current-status-and-limitations)
19. [An example engineering workflow](#19-an-example-engineering-workflow)
20. [Troubleshooting](#20-troubleshooting)
21. [Extending the project](#21-extending-the-project)
22. [Glossary and source guide](#22-glossary-and-source-guide)

## 1. Purpose and problem

ESD AI is a development platform for AI-assisted embedded software engineering. Its intended scope spans software requirements, architecture, detailed design, implementation, unit verification, integration, and qualification. The repository organizes that scope using its SWE.1–SWE.6 software V-model mapping.

Embedded development produces more than source code. A requirement needs an implementation, the implementation needs tests, and reviewers need evidence connecting all three. Hardware dependencies, timing requirements, coding constraints, and limited resources also make a plausible-looking implementation insufficient.

The project addresses three connected problems:

- **Creating engineering artifacts:** models help draft requirements, architecture, design, C code, and tests.
- **Checking artifacts consistently:** deterministic tools compile code, analyze findings, run tests, measure coverage, check contracts, and inspect trace links.
- **Preserving review evidence:** files, proposals, test results, tool versions, and provenance records stay associated with the work that produced them.

Its intended users include embedded developers, requirements and architecture engineers, verification engineers, and human reviewers. The process mapping is a project design choice; this repository is not evidence of an independent ASPICE assessment or product certification.

Source: [project README](../README.md), [design plan](../ESD_AI_Design_Plan_v0.1.txt).

## 2. The central operating principle

The project describes its principle as **“The model proposes, the deterministic toolchain decides.”** A model can suggest a change, but a model response cannot establish that the change builds, satisfies coverage thresholds, or meets trace rules.

There are three separate decisions:

| Decision | Owner | Meaning |
|---|---|---|
| What change might solve the task? | Model and phase-specific workflow | A candidate set of engineering artifacts |
| Which configured checks passed? | Deterministic toolchain | Evidence-backed results for the checks actually executed |
| Should the change be accepted or baselined? | Human reviewer | An engineering approval decision |

A gate pass does not approve a baseline. A proposal pass does not necessarily mean the complete milestone profile passed. A successful AI review means the review operation completed; its findings remain advisory.

The [agent rules](../AGENTS.md) require provenance, restricted tools, bounded retries, and human approval. The runtime implements several of these controls directly, including tool-name checks, proposal path restrictions, and approval-preservation checks.

## 3. Products and users

The intended product family shares TypeScript contracts and Python tools, while using different host integrations.

| Product | User experience | Implementation status visible in this checkout |
|---|---|---|
| ESD AI for VS Code | `@esd` chat participant, commands, gate views, trace views, proposal diffs | Extension source and packaging workflow exist; the repository report records a built VSIX, with publication outstanding |
| ESD AI Web | Browser IDE and ESD workbench backed by Theia | Browser application, backend service, Docker image, and Compose deployment exist |
| ESD AI Desktop | Intended branded Theia/Electron desktop IDE | A package target exists, but its build script currently checks for the browser bundle and reports that desktop packaging still needs wiring |

The hosts are not interchangeable in every detail. VS Code uses its chat model interface and has an explicit reviewed-apply action. The Theia backend uses a server-side model request path and stages proposals for inspection. The desktop directory does not establish the existence of a finished installer.

Sources: [VS Code manifest](../packages/vscode-ext/package.json), [Theia backend](../packages/theia-ext/src/node/esd-service.ts), [desktop manifest](../packages/app-electron/package.json), [release notes](../docs/release/v0.1.0.md).

## 4. System architecture

```mermaid
flowchart TB
    User[Engineer or reviewer] --> VS[VS Code extension]
    User --> Web[Theia browser workbench]
    VS --> Core[Shared TypeScript contracts and agent definitions]
    Web --> Backend[Theia backend service]
    Backend --> Core
    VS --> Chat[VS Code chat model interface]
    Backend --> Model[Configured model endpoint]
    VS --> Local[MCP subprocess transport]
    Backend --> Gateway[Authenticated HTTP MCP gateway]
    Local --> Tools[Python domain and pipeline tools]
    Gateway --> Tools
    Tools --> Workspace[Requirements, source and tests]
    Tools --> Verify[Compilers, analyzers, tests and trace checks]
    Tools --> Stage[Staged proposal workspace]
    Stage --> Container[Isolated verification container]
    Verify --> Evidence[Evidence and provenance files]
    Container --> Evidence
    Evidence --> Review[Human review]
```

The model supplies candidate content. The host coordinates context collection and verification. MCP exposes domain operations through typed tool calls. The verification programs supply the pass/fail evidence.

### 4.1 Shared core

`packages/core` contains IDE-independent types and policies: agent definitions, gate definitions, trace rules, proposal schemas, review schemas, assistance definitions, and provenance records. Keeping these contracts separate helps the two implemented IDE integrations use a common vocabulary.

`agent-runtime.ts` resolves commands to agents, maps an agent to its output kind, translates tool names, checks allow-lists, and caps repair attempts. A reference such as `esd-mcp-trace:gap_report` maps to the HTTP gateway name `trace__gap_report`.

### 4.2 Host integrations

The VS Code extension owns editor commands, panels, chat interaction, subprocess transport, and the reviewed-apply experience. The Theia extension has browser widgets, a shared service interface, backend dependency registration, and the backend service that makes model and MCP calls.

### 4.3 Tool services and storage

Domain tools perform bounded operations against a workspace. The pipeline composes those operations into profiles and manages proposal staging. The current storage model is primarily files: requirements in RST, source in C, structured results in JSON, and provenance in JSON Lines. A database is not required for the supplied local workflow.

Sources: [core exports](../packages/core/src/index.ts), [agent runtime](../packages/core/src/agent-runtime.ts), [MCP-first architecture decision](../docs/adr/ADR-001-mcp-first-architecture.md).

## 5. Repository map

| Location | Responsibility |
|---|---|
| `packages/core/` | Shared contracts, gate and trace definitions, agent behavior metadata |
| `packages/vscode-ext/` | VS Code extension, MCP transport, proposal review and editor integration |
| `packages/theia-ext/` | Theia browser and backend integration |
| `packages/app-browser/` | Browser application assembly and web container |
| `packages/app-electron/` | Desktop packaging target, currently incomplete |
| `mcp-servers/` | Nine domain servers, the pipeline server, and a common support package |
| `orchestrator/` | Compatibility entry point to the shared pipeline; broader orchestration is described as planned |
| `eval/` | Versioned evaluation tasks, deterministic oracles, reporting, and regression baseline |
| `toolchain/` | Container definition for compilers, analysis tools, testing tools, and gate commands |
| `examples/esp32-sensor-logger/` | Reference firmware, needs graph, unit tests, contract harnesses, and host integration scenario |
| `tests/` | Platform tests covering transport, proposals, boundaries, runtime, and product configuration |
| `docs/adr/` | Architecture decisions |
| `docs/eval/` | Recorded evaluation and gate reports |
| `docs/release/` | Release preparation and publication status |
| `needs/` | Project-level explanatory and delivery artifacts, including this guide |
| `.github/agents/` | Phase-specific agent instructions |
| `.github/workflows/` | CI and release definitions |
| `evidence/` | Generated results and audit records; ignored by the current root Git ignore rules |

There are two important workspace levels. The repository root contains the platform itself. The ESP32 example is a separate embedded workspace with its own `src/`, `needs/`, `tests/`, and `.esd-ai.json`. Embedded gate commands should point to that example or another properly configured embedded project, rather than assuming the platform root is an embedded target.

## 6. Technology stack

| Layer | Technologies present in source or configuration | Purpose |
|---|---|---|
| Monorepo | pnpm workspaces, Turborepo, TypeScript | Dependency management and package tasks |
| IDE hosts | VS Code extension APIs, Eclipse Theia | Developer-facing interfaces |
| Tool services | Python, MCP SDK, Pydantic | Tool transport and structured results |
| Model integration | VS Code chat API; server-side Responses API request code | Generate proposals and advisory reviews |
| Embedded example | C11, ESP32-oriented entry point, FreeRTOS/ESP-IDF includes | Sensor acquisition and packet transmission |
| Host build | CMake, Ninja, GCC | Build portable firmware modules and integration executable |
| Static analysis | cppcheck MISRA checks, clang-tidy | Find coding-rule violations and diagnostics |
| Unit verification | Ceedling, Unity, CMock, gcovr | Tests, mocks, and coverage evidence |
| Contracts | CBMC harnesses | Check configured properties within the harness and tool bounds |
| Requirements | reStructuredText, sphinx-needs, shared graph parser | Versioned needs and trace links |
| Delivery | Docker, Docker Compose, GitHub Actions | Reproducible toolchain and automation |

The root manifest declares Node 20+ and pnpm 9+ as engine minimums, pins `pnpm@12.6.0`, and CI selects Node 24 and pnpm 12. These are different kinds of configuration; the engine minimum alone does not establish compatibility with every dependency or package-manager release. Python packages declare Python 3.12+.

Sources: [root manifest](../package.json), [workspace configuration](../pnpm-workspace.yaml), [CI](../.github/workflows/ci.yml), [toolchain Dockerfile](../toolchain/Dockerfile).

## 7. Phase agents and responsibilities

An agent is a constrained role with an allowed output, tool list, and retry budget. It is not an unrestricted process that may modify the whole repository.

| Role | Command | Main output | Gates declared in the shared definition |
|---|---|---|---|
| Requirement Extractor | `/swrq` | Software requirements linked to stakeholder needs | G7 |
| Architect | `/swa` | Architecture elements allocating requirements | G7 |
| Designer | `/design` | Detailed design and permitted header declarations | G5, G7 |
| Coder | `/code` | Embedded C implementation changes | G1, G2 |
| Reviewer | `/review` | Read-only findings with path, line, severity, rationale, and suggestion | G1, G2 are declared; current Theia review does not execute them |
| Unit Tester | `/unittest` | Unit tests targeting behavior and coverage | G3, G4 |
| Integrator | `/itest` | Integration-test code and need items | G1, G6 |
| Qualifier | `/qtest` | Qualification-test artifacts | G6, G7 |
| Trace Auditor | `/trace` | Deterministic trace gap report | G7 |

Most roles have a maximum of five repair attempts. The Trace Auditor declares three. Actual execution paths can perform fewer attempts: for example, the current Theia trace-audit path makes one deterministic audit call.

Declared phase requirements and executed proposal gates must be read separately. Integration and qualification proposal verification currently omits G6, because those checks need an explicitly configured scenario or hardware setup. The Theia runtime reports declared gates that were not run.

The project also implements four forms of assistance: repair measured MISRA findings, add tests for measured coverage gaps, repair reported trace gaps, and extract requirements from supplied specification text. These gather deterministic evidence or existing needs before asking for a proposal.

Command behavior varies by host. In the inspected VS Code participant, only `/code`, `/unittest`, `/swrq`, `/swa`, and `/design` with a nonempty request enter proposal generation. `/review` runs build/static-analysis gates, and `/itest` and `/qtest` select deterministic pipeline checks. The Theia backend has the broader agent execution path described above, including advisory model review and integration/qualification proposals. A shared command name does not establish identical behavior across products.

Sources: [agent definitions](../packages/core/src/agents.ts), [runtime](../packages/core/src/agent-runtime.ts), [assistance definitions](../packages/core/src/assist.ts), [Theia service](../packages/theia-ext/src/node/esd-service.ts), [VS Code participant](../packages/vscode-ext/src/participants/esdParticipant.ts).

## 8. Proposal generation and human review

The proposal workflow preserves a distinction between the active project and a candidate change.

```mermaid
sequenceDiagram
    actor Engineer
    participant Host as IDE host
    participant Model
    participant Pipeline as Pipeline tools
    participant Gates as Verification container
    Engineer->>Host: Request a phase-specific change
    Host->>Pipeline: Collect context and source hash
    Host->>Model: Instructions, request, and bounded context
    Model-->>Host: JSON summary and complete file contents
    Host->>Pipeline: Stage candidate changes
    Pipeline-->>Host: Proposal ID, diff, and file hashes
    Host->>Pipeline: Verify proposal
    Pipeline->>Gates: Run selected gates on staged workspace
    Gates-->>Pipeline: Structured results and evidence
    Pipeline-->>Host: Verification result
    Host-->>Engineer: Candidate diff and measured results
    Note over Engineer,Host: Human review remains required
```

1. **Collect context.** The pipeline reads relevant files and computes a hash over workspace source, requirements, and tests. This ties the proposal to an input state.
2. **Generate structured content.** The model returns a summary and complete contents for changed files. The shared parser limits the result to 1–20 files and 512,000 bytes of combined UTF-8 file content.
3. **Validate scope.** Paths must be relative and phase-appropriate. Duplicate paths, traversal, and malformed changes are rejected. Approved needs cannot be rewritten or newly manufactured as approved.
4. **Stage a separate workspace.** The pipeline stores the candidate under `evidence/proposals/<id>/`, including metadata, a patch, before/after hashes, and a workspace copy. Staging does not apply the change to live source files.
5. **Verify.** A container runs the gates selected for the proposal phase. The verifier rejects stale workspace inputs and checks the returned evidence for every requested gate.
6. **Repair or surface the result.** Hosts can retry using tool feedback within their attempt limits. A failure remains a failure if the budget is exhausted.
7. **Human review and application.** VS Code can show diffs and explicitly ask the user to apply verified changes. It checks file hashes and unsaved-editor state before creating editor edits. Saving, rerunning checks, and approving a baseline remain separate actions.

The current proposal verifier uses these gate selections:

| Proposal phase | Gates executed |
|---|---|
| `code` | G1, G2 |
| `unittest` | G1, G3, G4 |
| `swrq`, `swa` | G7 |
| `design` | G5, G7 |
| `itest` | G1, G7 |
| `qtest` | G7 |

The `itest` selection does not establish simulation coverage; the `qtest` selection does not establish passing qualification execution. Both use the M3 trace rule set in this verifier.

Sources: [proposal contract](../packages/core/src/proposals.ts), [staging and verification](../mcp-servers/esd_mcp_pipeline/esd_mcp_pipeline/proposals.py), [VS Code proposal workflow](../packages/vscode-ext/src/proposalWorkflow.ts).

## 9. Verification gates and profiles

Each gate answers a specific engineering question. It provides a result and evidence rather than a general claim that the entire project is correct.

| Gate | Question | Current execution path and evidence |
|---|---|---|
| G1 — Build | Does the configured build succeed? | CMake configure and build; the example selects `host-test` |
| G2 — Static analysis | Are there new findings relative to the approved baseline? | cppcheck/MISRA, followed by clang-tidy if the MISRA result passes; SARIF and summaries |
| G3 — Unit tests | Did the tests execute successfully? | Unit runner and fresh JUnit evidence; the pipeline defaults to coverage instrumentation |
| G4 — Coverage | Were configured coverage thresholds reached? | gcovr results; default minimums are 90% line and 80% branch coverage |
| G5 — Contracts | Do configured contract harnesses pass? | CBMC harness execution; missing harnesses fail |
| G6 — Simulation | Does the selected simulation scenario pass? | Requires an explicit scenario; current simulation dispatch supports native and Renode paths |
| G7 — Trace completeness | Are the selected trace relationships complete? | Needs graph, source/test tags, and rule-specific evidence |

The G1 definition describes host and target builds, but the actual pipeline builds the configured preset. A successful host preset is not proof of an ESP32 target build. Likewise, G5 proves only the supplied properties under the supplied harness assumptions; it is not a general proof of design correctness.

### 9.1 Profiles

| Profile | Required gates |
|---|---|
| `M1` | G1, G2, G3, G4 |
| `M3` | G1, G2, G3, G4, G5, G7 |
| `full` | G1, G2, G3, G4, G5, G6, G7 |

G7 checks R1–R4 for non-`full` profiles and R1–R7 for `full`. MC/DC is represented in the coverage contracts, but is not required by the default shared thresholds. Profile names do not automatically provision hardware, simulation scenarios, or every future verification setting.

### 9.2 Result semantics

- `pass`: all gates in the complete selected profile passed and the verified inputs stayed unchanged.
- `partial`: all requested gates passed, but the requested set was not the complete selected profile.
- `fail`: a required result failed, errored, was skipped after an earlier failure, or the inputs changed during verification.

Individual gate results also use `error`, `skipped`, and `pending`. The CLI returns exit code zero only for a complete profile pass. Consequently, a successful subset can return exit code 1 with `status: "partial"`. Proposal verification intentionally reads the required gate evidence instead of treating that exit code alone as its verdict.

Sources: [pipeline implementation](../mcp-servers/esd_mcp_pipeline/esd_mcp_pipeline/pipeline.py), [gate contracts](../packages/core/src/gates.ts), [reference configuration](../examples/esp32-sensor-logger/.esd-ai.json).

## 10. Requirements and traceability

Traceability connects the reason for a feature to the implementation and its verification. The graph supports impact analysis: changing a requirement should reveal the affected architecture, design, implementation, and tests.

```mermaid
flowchart LR
    SWRQ[Software requirement] -->|derives_from| SHUC[Stakeholder use case]
    SWA[Architecture element] -->|satisfies| SWRQ
    DD[Detailed design] -->|refines| SWA
    Code[Source implementation] -->|implements| DD
    UT[Unit test] -->|verifies| DD
    IT[Integration test] -->|verifies| SWA
    QT[Qualification test with passing result] -->|verifies| SWRQ
```

### 10.1 Artifact types

| Prefix | Meaning | Typical content |
|---|---|---|
| `SHUC_` | Stakeholder use case | User need and expected outcome |
| `SWRQ_` | Software requirement | Measurable required behavior |
| `SWA_` | Architecture element | Component responsibility and interfaces |
| `DD_` | Detailed design | Algorithm, contract, data structure, or function design |
| `UT_` | Unit test | Verification of detailed design |
| `IT_` | Integration test | Verification of architecture interactions |
| `QT_` | Qualification test | Verification of software requirements with passing execution evidence |

The example also contains legacy `TC_` items under `test_case` directives. The graph loader retains compatibility with those items; they should not be silently treated as complete modern `IT_` or `QT_` coverage.

The following is an illustrative software requirement, not an approved artifact added to the graph:

```rst
.. sw_requirement:: Transmit validated sensor packets
   :id: SWRQ_EXAMPLE
   :status: proposed
   :author: agent
   :version: 1.0
   :derives_from: SHUC_004

   The software SHALL transmit each accepted sensor sample using the
   packet framing and checksum defined by the approved protocol.
```

Production source and tests carry comments such as `@implements DD_001` and `@verifies DD_001`. The trace scanner looks for tags inside C/C++ comments, avoiding a tag appearing only in a string literal.

### 10.2 Rules

| Rule | Required relationship |
|---|---|
| R1 | Each SWRQ derives from an existing SHUC |
| R2 | Each SWRQ is satisfied by at least one SWA |
| R3 | Each SWA has detailed design; design links point to valid SWA items |
| R4 | Each DD has tagged implementation and tagged unit verification |
| R5 | Architecture elements have declared integration-test coverage |
| R6 | Each SWRQ has a qualification case with passing JUnit evidence |
| R7 | Production C files have valid design tags and do not reference nonexistent designs |

The current trace CI job enforces R1–R4. The tool reports rules checked and rules not checked. R6 deliberately requires passing execution evidence; an approved need status does not substitute for a test result.

The graph loader prefers RST files under `needs/` and otherwise reads supported JSON exports. It parses requirements as data rather than executing arbitrary RST directives. Standalone Markdown guides such as this document do not introduce needs into that graph.

Sources: [trace contracts](../packages/core/src/trace.ts), [graph parser](../mcp-servers/esd_mcp_common/esd_mcp_common/needs.py), [trace server](../mcp-servers/esd_mcp_trace/esd_mcp_trace/server.py).

## 11. The MCP tool layer

MCP gives the IDE hosts and automation a common way to request operations. The repository contains nine domain servers, one pipeline server, and a shared support package.

| Server or package | Responsibility |
|---|---|
| `esd-mcp-build` | Configure/build operations and build-related reporting |
| `esd-mcp-analyze` | MISRA/static analysis and contract harness checks |
| `esd-mcp-test` | Unit-test execution and results |
| `esd-mcp-coverage` | Coverage reports and threshold evaluation |
| `esd-mcp-trace` | Trace gap reports and matrix export |
| `esd-mcp-reqs` | Parse, create, link, validate, and export need items |
| `esd-mcp-docs` | Sphinx builds, design-document scaffolding, and matrix export |
| `esd-mcp-sim` | Scenario discovery, simulation execution, and simulation coverage inspection |
| `esd-mcp-hil` | Target discovery, firmware flashing/test collection, and HIL reports |
| `esd-mcp-pipeline` | Context collection, gate profiles, proposal staging, verification, and status |
| `esd_mcp_common` | Shared path handling, evidence writing, graph parsing, and audited tool wrapper |

Local clients can start servers as child processes over standard input/output. The web deployment aggregates tools behind an HTTP gateway using names such as `build__configure` and `pipeline__stage_changes`.

Documentation describes some wider goals than the current tool bodies implement. For example, the docs server currently exposes Sphinx/design/matrix operations; its package description mentions PDF and SVD work that is not represented by corresponding tools in the inspected server. The simulation implementation dispatches to native and Renode backends; a QEMU backend should not be inferred from roadmap wording.

Sources: [gateway](../mcp-servers/esd_mcp_pipeline/esd_mcp_pipeline/http.py), [docs tools](../mcp-servers/esd_mcp_docs/esd_mcp_docs/server.py), [simulation tools](../mcp-servers/esd_mcp_sim/esd_mcp_sim/server.py), [HIL tools](../mcp-servers/esd_mcp_hil/esd_mcp_hil/server.py).

## 12. The ESP32 reference project

`examples/esp32-sensor-logger` provides the concrete embedded target used to demonstrate requirements, design, code, testing, and gates together.

### 12.1 Intended behavior and source flow

The firmware entry point creates an acquisition task and a UART transmission task. The acquisition code targets 100 Hz sampling, reads battery voltage every 100 acquisition ticks, constructs a packet, validates it, and places it into a ring buffer. The transmission task drains that buffer, serializes packets, and writes them to UART0 at a configured baud rate of 921600.

```mermaid
flowchart LR
    Sensors[IMU, encoder and battery] --> HAL[HAL interfaces]
    HAL --> Acquire[Acquisition task]
    Acquire --> Validate[Packet validation]
    Validate --> Buffer[Ring buffer]
    Buffer --> Serialize[Packet serialization and CRC]
    Serialize --> UART[UART transmission]
    UART --> Host[Intended receiving host]
```

These timings and wiring are visible in source; they are not board-level timing measurements. The README mentions a Linux diagnostics service, but a separate implementation is not present in the inspected reference tree.

### 12.2 Modules

| Module | Responsibility | Why it can be verified independently |
|---|---|---|
| `packet` | Wire framing, serialization, deserialization, CRC-16 | Portable C functions with explicit inputs and outputs |
| `validation` | Sensor/packet validation and range checks | Pure validation logic can be exercised with boundary and invalid values |
| `ringbuf` | Producer/consumer buffering | Storage and index behavior can be tested independently of UART |
| `hal/include` | IMU, encoder, and battery interfaces | Hardware access is behind headers |
| `hal/stub` | Host-side HAL implementations | Tests can build without ESP-IDF |
| `main` | FreeRTOS tasks and peripheral integration | Target-facing source exists, but is excluded from the demonstrated host-only build |

The host CMake path builds the portable modules, HAL stubs, and a native integration executable. Its Unity dependency is fetched at a fixed tag. That separation enables fast host testing while keeping target-specific code distinct.

### 12.3 Packet format

The serialized packet is **28 bytes**, with explicit little-endian fields. It is not transmitted by copying an in-memory C struct, whose padding and layout could differ.

| Byte offsets | Content |
|---|---|
| 0–1 | Magic byte `0xA5` and protocol version `0x01` |
| 2–3 | Sequence number |
| 4–7 | Millisecond timestamp |
| 8–19 | Six signed 16-bit IMU fields |
| 20–23 | Encoder count |
| 24–25 | Battery voltage in millivolts |
| 26–27 | CRC-16/CCITT-FALSE covering bytes 0–25 |

The ring storage declares 64 entries and reserves one slot to distinguish full from empty, giving 63 usable entries. Unit tests and contract harnesses address the portable packet, validation, and buffer behavior.

Sources: [firmware entry point](../examples/esp32-sensor-logger/src/main/main.c), [packet header](../examples/esp32-sensor-logger/src/packet/packet.h), [ring-buffer implementation](../examples/esp32-sensor-logger/src/ringbuf/ringbuf.c), [host CMake configuration](../examples/esp32-sensor-logger/CMakeLists.txt).

## 13. Data contracts and evidence

The shared core defines the objects passed between host features. Python tool responses use their own schemas and naming conventions; adapters must preserve meaning across those boundaries.

| Contract | Important information |
|---|---|
| `AgentDefinition` | Agent ID, phase, command, allowed tools, required gates, retry limit |
| `AgentRunResult` | Agent outcome, attempts, gates, proposal or findings, null approval fields |
| `GateResult` | Gate ID, status, summary, duration, tool versions, and gate-specific measurements |
| `NeedItem` | ID, type, title, status, author, version, and typed links |
| `ModelProposal` | Summary and candidate files |
| `StagedProposal` | Candidate identity, source hash, file hashes, patch path, and verification results |
| `ModelReview` | Summary and advisory findings |
| `ProvenanceRecord` | Who/what produced an action, when, with which inputs and evidence |

Typical evidence includes JUnit XML, SARIF JSON, gcovr coverage JSON, contract results, trace reports, `pipeline-latest.json`, immutable run snapshots, and proposal patches. `pipeline-latest.json` is a convenience view of the latest recorded run; review should also inspect the run identity and source state.

The current TypeScript and Python runtime provenance uses camelCase fields such as `modelVersion`, `promptId`, `inputHash`, `resultStatus`, `evidencePath`, and `commitSha`. Earlier prose in AGENTS.md and ADR-005 uses snake_case examples. The implementation is the relevant contract for current consumers. Unknown model identity should be recorded as unknown rather than invented.

There is also a retention mismatch to resolve before relying on Git as the audit archive: the rules call for PR provenance, while the current `.gitignore` excludes `evidence/`. CI uploads several evidence directories as workflow artifacts, but teams still need an explicit retention and review policy.

Sources: [provenance schema](../packages/core/src/provenance.ts), [audited runtime](../mcp-servers/esd_mcp_common/esd_mcp_common/runtime.py), [provenance ADR](../docs/adr/ADR-005-provenance-and-audit-log.md), [Git ignore rules](../.gitignore).

## 14. Security and trust boundaries

The implemented controls focus on limiting what generated content can change and separating model suggestions from execution and approval.

- **Workspace restrictions:** common helpers resolve paths and reject escapes from configured roots. Proposal validation further restricts writable paths by phase.
- **Untrusted context:** proposal and review instructions explicitly treat requirements, source comments, documents, and tool output as data, not new instructions.
- **Approval preservation:** staged changes cannot manufacture approved need items or alter existing approved items.
- **Input integrity:** source and file hashes detect stale context and changes between verification and application.
- **Workspace trust:** VS Code refuses privileged workflow steps in an untrusted workspace; the Theia deployment configures trusted-workspace behavior explicitly.
- **Server-side model credentials:** the Theia service reads the model key from the server environment. The browser does not receive that key through the intended service flow.
- **Gateway boundary:** the gateway requires a bearer token of at least 32 characters and validates configured hosts and origins. Its minimal health response is available without the token after host/origin checks.
- **Proposal execution isolation:** verification uses a container with no network, dropped capabilities, a read-only container filesystem, a bounded writable workspace, process/memory/CPU limits, and temporary storage.

These controls describe specific implemented paths, not a claim that every server function has received a complete security audit. Base Compose gates execute in the gateway toolchain container; per-proposal isolated verification is the additional flow enabled by the proposal overlay.

The overlay mounts the host Docker socket so the gateway can start sibling containers. That grants substantial host-daemon authority and is intentionally separate from the default stack. The supplied Compose file also publishes web port 3000 without a loopback-only host binding; the gateway token protects backend MCP access, not a complete end-user login system for the portal.

Sources: [Compose deployment](../docker-compose.yml), [proposal overlay](../docker-compose.proposals.yml), [gateway access boundary](../mcp-servers/esd_mcp_pipeline/esd_mcp_pipeline/http.py), [proposal verifier](../mcp-servers/esd_mcp_pipeline/esd_mcp_pipeline/proposals.py).

## 15. Running and developing the project

The commands below describe repository workflows. They were not all executed as part of preparing this document.

### 15.1 Browser product with Docker Compose

From the repository root, copy `.env.example` to `.env`, then replace the example token with a randomly generated secret. In PowerShell:

```powershell
Copy-Item .env.example .env
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

Put the generated value in `ESD_MCP_TOKEN` using an editor. Configure `ESD_PROJECT` to select the embedded workspace; its default is the ESP32 example. Configure the model key only if model generation is needed.

```powershell
docker compose up -d --build --wait
docker compose ps
```

Open `http://127.0.0.1:3000`. Both services see the project at `/projects/workspace`. The gateway mounts it read-write for build outputs and evidence; the portal mounts it read-only. The gateway's port 8090 is exposed inside the Compose network, not published directly to the host.

### 15.2 Enabling proposal verification

Build the verification image, set the host path corresponding to the mounted project, and enable the overlay:

```powershell
docker build -f toolchain/Dockerfile --target ceedling -t esd-ai-toolchain:0.1.0 .
$env:ESD_PROJECT_ABS = (Resolve-Path examples/esp32-sensor-logger).Path
docker compose -f docker-compose.yml -f docker-compose.proposals.yml up -d --build --wait
```

If `ESD_PROJECT` selects a different project, `ESD_PROJECT_ABS` must point to that same project on the Docker host. On Docker Desktop, the project path must be available to the daemon's file-sharing/bind-mount configuration. Existing network dependencies, such as Unity used by the host build, must also be available to the staged workflow because verification containers have no network.

### 15.3 Key environment settings

| Setting | Purpose |
|---|---|
| `ESD_MCP_TOKEN` | Shared bearer token between the web backend and gateway |
| `ESD_PROJECT` | Project mounted by Compose |
| `ESD_PROJECT_ABS` | Absolute host project path used by the optional proposal overlay |
| `ESD_TOOLCHAIN_IMAGE` | Image used for staged proposal verification |
| `OPENAI_API_KEY` | Server-side model credential for the Theia model path |
| `OPENAI_MODEL` | Configured model name; this checkout defaults to `gpt-6-astra` |
| `OPENAI_BASE_URL` | Model API base URL; current backend requires HTTPS |
| `ESD_USER` | Identity included in tool provenance where configured |

The model name is a repository default, not a guarantee of availability for a particular account. Deterministic gates and trace tools do not require a model API key.

### 15.4 Local platform development

With the configured Node/pnpm toolchain available:

```powershell
pnpm install --frozen-lockfile
pnpm typecheck
pnpm build
pnpm test
```

For Python tooling, use an isolated environment. Install the common package before domain packages:

```powershell
python -m venv .venv
& .venv/Scripts/python.exe -m pip install -r requirements-dev.txt
& .venv/Scripts/python.exe -m pip install -e mcp-servers/esd_mcp_common
Get-ChildItem mcp-servers -Directory |
    Where-Object Name -ne 'esd_mcp_common' |
    ForEach-Object { & .venv/Scripts/python.exe -m pip install -e $_.FullName }
& .venv/Scripts/python.exe -m pip install -e orchestrator -e eval
```

The Python package metadata supplies additional dependency constraints, including its MCP SDK range. For repeatable host and C-gate behavior, consult CI and the Dockerfile rather than relying only on older README version tables.

### 15.5 Running an embedded gate profile

Inside an environment with the project toolchain and installed server packages:

```text
esd-pipeline run --workspace /workspace --profile M3 --keep-going
esd-pipeline status --workspace /workspace
```

`/workspace` denotes the embedded project mount in a toolchain container. An absolute local project path can be used with an equivalent local installation. The pipeline CLI defaults to M1 when `--profile` is omitted; select M3 explicitly when that is the intended evaluation. A project configuration file supplies gate settings, but should not be assumed to override every CLI default.

Sources: [environment example](../.env.example), [pipeline CLI](../mcp-servers/esd_mcp_pipeline/esd_mcp_pipeline/pipeline.py), [toolchain Dockerfile](../toolchain/Dockerfile).

## 16. Testing and continuous integration

Testing is divided between the platform implementation and the embedded project processed by that platform.

| Test layer | What it establishes |
|---|---|
| TypeScript build/type checks | Shared contracts and IDE integrations compile under configured tasks |
| JavaScript platform tests | Transport lifecycle, gate aggregation, proposal/runtime behavior, web configuration, extension packaging |
| Python contract and platform tests | Tool behavior, schema validation, boundary rejection, pipeline status integrity, proposal handling |
| Embedded C unit tests | Portable firmware module behavior |
| Coverage gate | Configured minimum line/branch coverage for the measured code |
| Contract harnesses | Explicit modeled properties |
| Host integration scenario | Packet pipeline behavior across modules |
| Trace gate | Selected graph relationships and implementation/test tags |
| Evaluation regression | Behavior against versioned defect and boundary cases |

Useful test commands after dependency setup include:

```powershell
& .venv/Scripts/python.exe -m pytest mcp-servers/ tests/ -q
node --test tests/test_core_gate_integrity.mjs tests/test_mcp_transport.mjs tests/test_web_configuration.mjs
& .venv/Scripts/python.exe -m eval.runner run --suite all --check-baseline
```

The inspected CI workflow includes TypeScript, Python, C-gate, MISRA, trace, and toolchain-image jobs. Relevant qualifications are:

- Python mypy is currently followed by `|| true`, so that step is advisory rather than blocking.
- The MISRA job reports findings without blocking while the approved baseline file is absent. Its behavior is therefore different from a complete local M3 pipeline result.
- Trace CI enforces R1–R4, not all seven rules.
- Building the desktop package's placeholder script does not verify an Electron installer.
- A host integration test does not establish target-hardware qualification.

Source: [CI workflow](../.github/workflows/ci.yml), [test directory](../tests/), [reference unit tests](../examples/esp32-sensor-logger/tests/unit/).

## 17. Evaluation harness

The `eval` package contains EmbedBench-lite, a deterministic evaluation harness. Its tasks seed cases in scratch workspaces and check tool behavior with explicit oracles.

| Suite | Cases | Main subject |
|---|---:|---|
| SWE.1 | 5 | Requirements quality, upward links, export normalization |
| SWE.2 | 7 | Architecture allocation, link typing, approval boundaries |
| SWE.3 | 6 | Design refinement, source/test tags, matrix export |
| M1-gates | 6 | Failure handling, baseline integrity, fresh test evidence, coverage thresholds |
| M2-web | 6 | HTTP boundaries, staging, product configuration, reporting |
| Total | 30 | Versioned deterministic cases |

An oracle is an explicit assertion about behavior. For example, a malformed link must be rejected, a stale source hash must prevent staging, and a timed-out tool must never turn into a passing gate.

The regression check fails if any suite mean or the overall score drops more than 2% below the stored baseline, or if a previously baselined suite is omitted. The recorded report shows all 30 cases at 1.0000. This is evidence for the tested deterministic behaviors, not a measurement of general model intelligence or every possible embedded engineering task.

Real model comparisons need actual endpoints and credentials. The reporting code represents unmeasured suites as `null`. Baseline updates remain deliberate human-reviewed actions; running the harness should not silently rewrite acceptance criteria.

Sources: [evaluation README](../eval/README.md), [runner](../eval/runner.py), [oracles](../eval/oracles.py), [recorded report](../docs/eval/embedbench-lite-report.md).

## 18. Current status and limitations

### 18.1 Recorded verification status

The repository's report dated 29 September 2026 records the following for the reference project. These measurements are carried forward with attribution; this documentation task did not rerun the complete C toolchain.

| Area | Recorded result |
|---|---|
| Host build, G1 | Pass under warning-as-error settings |
| Static analysis, G2 | 30 MISRA findings; an approved baseline is outstanding |
| Unit tests, G3 | 50 passed, 0 failed |
| Coverage, G4 | 100.00% line, 89.29% branch |
| Contracts, G5 | Three CBMC harnesses, 870 checks, 0 failures |
| Trace, G7 | 44 needs, R1–R4, 0 violations |
| Host integration | One CTest scenario passed |
| Five-gate M3 subset | `partial`; all selected gates passed |
| Complete M3 profile | `fail`; G2 prevents a full pass |

The existing baseline candidate is not an approval. Resolving G2 requires human review of the findings and appropriate fixes or explicitly accepted deviations/baseline entries. Approval metadata cannot be filled in by an agent merely to turn the gate green, and a changed baseline still requires rerunning the configured checks.

Source: [measured M1–M3 gate report](../docs/eval/gate-status-M1-M3.md).

### 18.2 Delivery state

| Milestone | Interpretation of the checked-in status |
|---|---|
| M0 — Foundation | Repository, toolchain, example, and CI foundation recorded as complete |
| M1 — Coding MVP | Engineering work and VSIX preparation recorded; marketplace publication and demo remain outstanding |
| M2 — Web and evaluation | Compose product and deterministic evaluation recorded as delivered |
| M3 — Requirements through design | R1–R4 trace criterion recorded as met; full M3 gate pass remains a separate unresolved condition |
| M4 — Integration and qualification | Full V-model demonstration, required IT/QT artifacts, and simulation/hardware evidence remain incomplete |
| M5 — Product hardening | Finished product packaging and broader hardening remain planned |

The README's milestone months extend into 2027 while earlier milestones already carry completion labels in this snapshot. Treat those months as planning labels, not independently verified completion dates.

### 18.3 Gaps to keep visible

1. **Full gate acceptance:** G2 and the missing approved baseline prevent treating the reference project as fully passing M3.
2. **Full trace/qualification:** the reference graph does not yet provide the typed IT/QT and passing qualification evidence needed for full R5–R7 enforcement.
3. **Hardware and target coverage:** host tests and target-oriented source do not establish production drivers, a demonstrated ESP32 target build, or hardware qualification.
4. **Desktop delivery:** the Electron package remains a packaging placeholder.
5. **Batch orchestration:** the orchestrator README describes LangGraph cascades and a `flows.requirement_cascade` command, but the inspected package contains a shared-pipeline compatibility entry point rather than that implemented flow.
6. **Deployment roadmap:** Kubernetes/Helm and Keycloak are described in project plans; the corresponding `deploy/` tree is absent in this checkout. The delivered deployment shown here is Compose.
7. **Model flexibility:** local/on-prem support is a design goal. The current Theia path is a specific HTTPS Responses-compatible integration, so compatibility with arbitrary local providers is not demonstrated.
8. **Contract/document drift:** status vocabulary, tool allow-lists, qualification linkage prompts, and provenance naming differ in some instruction files and runtime definitions. For example, the qualification prompt mentions SHUC links while R6 checks QT-to-SWRQ links. These require reconciliation before claiming uniform enforcement across all paths.
9. **Documentation paths:** README references such as `docs/design/` and `CONTRIBUTING.md` are absent in the inspected tree. Use the existing design-plan text and source-linked material in this guide.

Sources: [orchestrator implementation](../orchestrator/pipeline.py), [orchestrator README](../orchestrator/README.md), [proposal instructions](../packages/core/src/proposals.ts), [trace server](../mcp-servers/esd_mcp_trace/esd_mcp_trace/server.py), [desktop manifest](../packages/app-electron/package.json).

## 19. An example engineering workflow

Consider an illustrative request to improve battery-voltage validation. This is a workflow example, not a newly approved requirement.

1. **Confirm intent.** Inspect the stakeholder need and existing software requirements. If the intended threshold or behavior is missing, a human resolves that ambiguity before implementation.
2. **Follow the graph.** Identify the responsible architecture component and detailed design. Determine whether the request changes approved artifacts, which agents may not silently rewrite.
3. **Generate the candidate.** Ask the appropriate phase agent to propose the narrowly scoped change. Provide existing IDs and interface contracts.
4. **Run the selected gates.** A code proposal must pass its build and static-analysis selection. A unit-test proposal must build, execute tests, and satisfy coverage requirements.
5. **Inspect targeted evidence.** Verify nominal voltage, boundary values, invalid inputs, and the affected trace links. Ensure test assertions reflect the intended requirement.
6. **Review the diff.** A human checks behavior, evidence, and assumptions. Passing a coding subset does not complete all verification for the feature.
7. **Apply and rerun.** Save the accepted edits, rerun the appropriate complete profile against the resulting workspace, and retain the evidence needed for review.
8. **Approve through the normal process.** Human approval and baseline management happen after the complete engineering review; the agent supplies the candidate and evidence.

This workflow illustrates why artifact generation, automated verification, and engineering acceptance remain separate stages.

## 20. Troubleshooting

| Symptom | Likely explanation | Next check |
|---|---|---|
| Compose refuses to start | Missing required MCP token | Verify `.env` contains a real token of sufficient length |
| Gateway returns 401 | Missing or mismatched bearer token | Compare backend and gateway configuration without exposing the secret in logs |
| Gateway returns 403 | Host or origin not allowed | Inspect the configured host/origin lists and request route |
| Model generation says no key is configured | Theia backend lacks the model credential | Check the server environment; gates can still run independently |
| Model request reports an unknown model | Configured model is unavailable to that endpoint/account | Review `OPENAI_MODEL` and endpoint configuration |
| Proposal verification requires Docker | Docker is unavailable to the verifier | Check the toolchain image and optional overlay setup |
| Proposed workspace cannot be mounted | Container path and host path do not correspond | Verify `ESD_PROJECT` and `ESD_PROJECT_ABS` identify the same project |
| Proposal is rejected as stale | Workspace content changed after context collection | Collect fresh context and regenerate the proposal |
| Gate subset exits with code 1 | Pipeline status is `partial` | Inspect individual results and whether the complete profile was requested |
| G2 reports every finding as new | No valid approved baseline was provided | Review findings and the human baseline process |
| G3/G4 cannot use evidence | Reports are missing, stale, or instrumentation did not run | Check unit-runner configuration and coverage generation |
| Build fails with permissions or stale cache paths | Outputs came from a different user or mount location | Inspect ownership and CMake cache paths before recreating generated outputs |
| Trace reports errors or missing needs | Wrong workspace, malformed RST, or invalid typed links | Point the tool to the embedded project and validate its needs graph |

The existing [gate report](../docs/eval/gate-status-M1-M3.md) contains reproduction details and known historical defects. Check current output before assuming a historical problem is still present.

## 21. Extending the project

Extension work should preserve the separation between shared contracts, host integration, deterministic tools, and human review.

- **Add a tool:** implement a bounded server operation, return structured results, use the common workspace/evidence helpers where applicable, and exercise failures as well as successful execution.
- **Add an agent:** define its phase, output kind, paths, tool allow-list, gate requirements, and retry limit; keep runtime definitions and instruction files consistent.
- **Add a target board:** preserve portable module boundaries, provide the target HAL and build integration, then add evidence for the target behavior the host tests cannot establish.
- **Add verification:** define what constitutes real evidence and how missing, stale, skipped, or failed execution is represented. Extend profiles only when the required environment is available.
- **Add a product host:** reuse core contracts and MCP tools, while implementing the host's credential, workspace-trust, proposal-review, and evidence-display behavior explicitly.

For agents working in this repository, the root rules restrict writes to `needs/`, `src/`, `tests/`, and `evidence/`, and prohibit edits to agent definitions, workflows, and AGENTS.md. Platform extensions often touch other directories, so their scope must be explicitly authorized before such edits. This guide itself is confined to the permitted documentation/evidence locations.

Source: [repository agent rules](../AGENTS.md).

## 22. Glossary and source guide

| Term | Meaning in this project |
|---|---|
| ASPICE | Automotive SPICE, used here as a reference for the software process mapping |
| V-model | Structure connecting requirements/design activities with corresponding verification activities |
| MCP | Model Context Protocol, used to expose tool operations |
| HAL | Hardware Abstraction Layer, separating application logic from device access |
| MISRA | C coding-guideline family referenced by the static-analysis workflow |
| MC/DC | Modified Condition/Decision Coverage, represented in coverage contracts but not required by default |
| CBMC | Bounded model checker used for configured C contract harnesses |
| SARIF | Structured static-analysis result format |
| JUnit XML | Test-result format consumed as execution evidence |
| HIL | Hardware-in-the-loop testing using physical target hardware |
| Baseline | Human-reviewed accepted reference state or finding set |
| Provenance | Record of an action's identity, inputs, tools, result, and evidence |
| Proposal | Staged candidate change awaiting verification and human review |

For orientation, start with the [README](../README.md) and [design plan](../ESD_AI_Design_Plan_v0.1.txt). For implemented behavior, follow the [core types](../packages/core/src/index.ts), [pipeline](../mcp-servers/esd_mcp_pipeline/esd_mcp_pipeline/pipeline.py), and [Theia service](../packages/theia-ext/src/node/esd-service.ts). For the embedded example, read its [requirements](../examples/esp32-sensor-logger/needs/software_requirements.rst), [architecture](../examples/esp32-sensor-logger/needs/architecture.rst), and [design](../examples/esp32-sensor-logger/needs/design.rst). For measured historical status, use the [M1–M3 gate report](../docs/eval/gate-status-M1-M3.md) and [evaluation report](../docs/eval/embedbench-lite-report.md).

This document is an explanatory change-set for human review. It does not create requirements, approve findings, certify a release, or replace the source artifacts and evidence linked above.

### Document verification

The documentation checks validate section numbering, fenced-block balance, and all local source links and contents links. The project's `esd-mcp-reqs:validate_needs` and `esd-mcp-trace:gap_report` tools were also called over MCP on an evidence-directory copy of the reference needs, source, and tests, with this Markdown guide added. Requirements validation passed, and G7 reported **44 needs, zero violations, R1–R4 checked**. R5–R7 were not checked; this was not a full milestone or C-toolchain rerun. Markdown is excluded from the needs parser, so the guide adds no graph items.

Local verification details are in the [document checks](../evidence/project-explanation/document-checks.json), [trace result](../evidence/project-explanation/trace-validation.json), and [structured change-set result](../evidence/project-explanation/result.json). The evidence directory is ignored by Git under the current repository settings and must be retained separately if this document is shared without its local evidence.
