# ADR-002: Eclipse Theia for Desktop and Web Products

**Date:** 2026-09-26
**Status:** Accepted
**Author:** Dhruvi Vaishnav

---

## Context

ESD AI targets three delivery vehicles: a VS Code extension, a branded desktop
IDE, and a browser-based IDE. The extension (VS Code) is straightforward.
For the desktop and web products the question is which IDE framework to use.

Requirements:
- Must support the same extension code as the VS Code extension (or near-identical).
- Web product must run compilers and tools server-side (not in the browser sandbox).
- Desktop product must support native USB/serial for hardware flashing.
- Must be open-source and usable in a commercial product.
- Must have first-class AI agent support (tool registration, chat participant analogue).

Candidates:

1. **VS Code web extension (vscode.dev / github.dev)**
   — Cannot spawn processes. Compilers cannot run. ❌

2. **Code OSS / VS Codium on a remote server**
   — Requires Code Server. Not a true browser IDE; branding is complex; EPL vs MIT licence nuances.

3. **Eclipse Theia (EPL-2.0)**
   — Open-source IDE framework by TypeFox/Eclipse Foundation. Shares the Monaco editor and large parts of the VS Code extension API. Extensions targeting VS Code APIs generally work in Theia with minimal changes. Theia AI provides agent/tool registration. Theia Cloud offers Kubernetes-hosted per-user workspaces. Theia Electron supports desktop packaging.

4. **Gitpod (open-source core)**
   — Focuses on ephemeral workspaces; branding and self-hosting are complex.

---

## Decision

**Use Eclipse Theia** for both the desktop product (Theia + Electron,
`packages/app-electron`) and the web product (Theia browser mode,
`packages/app-browser`).

Key points:
- Extensions in `packages/vscode-ext` target the VS Code extension API.
  The Theia extension (`packages/theia-ext`) wraps these with Theia AI
  agent registrations and product branding; code duplication is minimal.
- Web deployment uses **Theia Cloud** on Kubernetes: per-user pods,
  extensions run in the server-side backend (not the browser), so
  compilers and MCP servers execute there.
- Desktop packaging via Theia Electron gives installers for Windows and Linux.
- `Theia AI` (the AI agent layer added to Theia) maps cleanly onto the same
  MCP tool servers used by the VS Code extension (ADR-001).

---

## Consequences

**Positive:**
- Shared extension code (VS Code API) works across all three products.
- Server-side execution in Theia Web solves the "web extension cannot spawn
  processes" constraint cleanly.
- Theia Cloud handles pod lifecycle, ingress, and session management.
- EPL-2.0 is compatible with Apache-2.0 for the parts we own.

**Negative / Tradeoffs:**
- Theia has a smaller community than VS Code. Some VS Code extensions may not
  be compatible without adjustments.
- Theia Electron desktop app requires maintaining a separate build target and
  installer pipeline.
- Theia Cloud adds operational complexity (Kubernetes, Helm, Keycloak).
  Deferred to milestone M5 to keep M0–M1 simple.

---

## Compliance with Design Principles

- P3 One core, three products ✓ (shared extension code, Theia bridges the gap)
- P2 MCP-first tool layer ✓ (Theia AI registers same MCP servers)
- ADR-001 MCP-first architecture is a prerequisite and remains valid.
