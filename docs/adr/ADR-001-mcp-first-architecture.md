# ADR-001: MCP-First Tool Architecture

**Date:** 2026-09-26
**Status:** Accepted
**Author:** Dhruvi Vaishnav

---

## Context

ESD AI needs to expose embedded-toolchain capabilities (build, static analysis,
testing, coverage, simulation, HIL, traceability) to AI agents. The toolchain
must work across three host environments: VS Code extension, Theia desktop app,
and Theia web (server-side). It must also be usable from CI pipelines and from
external AI tools (Claude Code, Cline, etc.).

Candidate approaches considered:

1. **VS Code extension API** — Language Model Tools registered via the VS Code
   extension API. Tightly coupled to VS Code; not reusable by Theia or CI.

2. **REST/gRPC service** — A backend service exposing toolchain operations via
   HTTP. Requires network setup, service discovery, and authentication even for
   local development.

3. **MCP (Model Context Protocol)** — A lightweight JSON-RPC protocol designed
   for AI tool use. Supports stdio (local process) and HTTP (remote/web)
   transports. First-class support in VS Code (GitHub Copilot), Theia AI,
   Claude Code, and LangGraph.

---

## Decision

**All toolchain logic is implemented as MCP servers** (one per domain).
IDE hosts (VS Code extension, Theia extension) register and start these servers;
they do not implement tool logic themselves.

MCP servers:
- `esd-mcp-build` — CMake configure, build, clean, size report
- `esd-mcp-analyze` — clang-tidy, cppcheck + MISRA → SARIF
- `esd-mcp-test` — Ceedling / GoogleTest → JUnit
- `esd-mcp-coverage` — gcovr (line, branch, MC/DC) → JSON
- `esd-mcp-sim` — Renode / QEMU (MCP Tasks for long-running)
- `esd-mcp-hil` — labgrid, serial, CAN
- `esd-mcp-trace` — sphinx-needs gap report, matrix
- `esd-mcp-reqs` — create/update/lint needs items, ReqIF export
- `esd-mcp-docs` — datasheet PDF → Markdown, SVD register lookup

Transport:
- **VS Code / Desktop**: stdio (MCP server as child process of extension host)
- **Web**: HTTP (MCP server runs in Theia backend pod, reached via authenticated HTTP)

---

## Consequences

**Positive:**
- Same MCP servers work from VS Code, Theia, Claude Code, Cline, LangGraph CI flows.
- IDE hosts are thin — packaging varies, tool logic does not.
- Explicit tool allow-lists per agent are enforceable at the MCP registration layer.
- Tool contracts (Pydantic schemas → JSON Schema) are testable independently of any IDE.
- Upgrades to VS Code/Theia APIs do not require changes to tool servers.

**Negative / Tradeoffs:**
- MCP protocol adds a serialisation round-trip vs. a direct in-process call.
  Acceptable: toolchain operations (compile, test, analysis) dominate latency.
- stdio MCP servers require the extension to manage child-process lifecycle
  (startup, restart on crash, shutdown).
- HTTP MCP over the web requires OAuth 2.1 audience-bound token handling per
  request.

---

## Compliance with Design Principles

- P2 MCP-first tool layer ✓
- P3 One core, three products ✓ (logic in MCP servers, not in IDE packages)
- P6 Least privilege per agent ✓ (enforced by per-agent tool allow-list)
