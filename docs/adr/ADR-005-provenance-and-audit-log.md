# ADR-005: Provenance and Audit Log Design

**Date:** 2026-09-26
**Status:** Accepted
**Author:** Dhruvi Vaishnav

---

## Context

For ASPICE compliance and auditability, every agent action must be traceable:
what model was used, which prompt, which tool versions, what the inputs and
outputs were, and who approved the result.

---

## Decision

Each agent action appends one JSON-Lines record to `evidence/provenance.jsonl`:

```jsonc
{
  "timestamp": "2026-10-01T12:34:56Z",   // ISO 8601
  "user": "parth",                         // human who triggered the action
  "agent": "coder",                        // phase agent id
  "model": "claude-opus-5",               // model name
  "model_version": "20261001",            // model snapshot / API version
  "prompt_id": "unit-test-design@1.2.0", // skill file name + version
  "skill_versions": {                      // all skills loaded for this action
    "coding-guidelines": "1.0.0",
    "unit-test-design": "1.2.0"
  },
  "tool": "esd-mcp-test:run_unit_tests",  // MCP server:tool_name
  "tool_version": "0.1.0",               // MCP server version
  "input_hash": "sha256:abc123...",       // SHA-256 of serialised tool input
  "result_status": "pass",               // pass | fail | error
  "evidence_path": "evidence/junit-2026-10-01T12-34-56.xml",
  "commit_sha": "a1b2c3d4",             // Git commit of the artifact being built
  "reviewer": null,                       // null until human reviews
  "decision": null                        // null | "approved" | "rejected"
}
```

Provenance records are append-only. The `reviewer` and `decision` fields are
filled in by the Review Panel when a human approves or rejects.

---

## Consequences

- `evidence/provenance.jsonl` is committed to Git as part of every agent PR.
- The Trace Explorer and Gate Dashboard can read provenance to show audit history.
- The field `input_hash` allows replay and diff of agent runs.
- Optional: export to Langfuse (self-hosted) for richer observability dashboards.
