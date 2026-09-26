/**
 * Provenance record schema — one JSONL line per agent action.
 * See ADR-005 for design rationale.
 */

import type { AgentId } from "./agents";
import type { GateStatus } from "./gates";

export interface ProvenanceRecord {
  /** ISO 8601 timestamp */
  timestamp: string;
  /** Username who triggered the action */
  user: string;
  agent: AgentId;
  /** Model name, e.g. "claude-opus-5" */
  model: string;
  /** Model snapshot / API version */
  modelVersion: string;
  /** Skill file name + semver, e.g. "unit-test-design@1.2.0" */
  promptId: string;
  /** All skills loaded for this action */
  skillVersions: Record<string, string>;
  /** "<mcp-server>:<tool_name>" */
  tool: string;
  /** MCP server semver */
  toolVersion: string;
  /** SHA-256 of serialised tool input */
  inputHash: string;
  resultStatus: GateStatus;
  /** Relative path to evidence file */
  evidencePath?: string;
  /** Git commit of the artifact being built */
  commitSha?: string;
  /** null until human reviews */
  reviewer: string | null;
  /** null | "approved" | "rejected" */
  decision: "approved" | "rejected" | null;
}

/** Serialise a provenance record to a single JSONL line. */
export function serialiseProvenance(record: ProvenanceRecord): string {
  return JSON.stringify(record);
}

/** Parse a single JSONL line back to a provenance record. */
export function parseProvenance(line: string): ProvenanceRecord {
  return JSON.parse(line) as ProvenanceRecord;
}

/** Build a minimal provenance record for a tool call. */
export function createProvenanceRecord(
  params: Pick<
    ProvenanceRecord,
    | "user"
    | "agent"
    | "model"
    | "modelVersion"
    | "promptId"
    | "skillVersions"
    | "tool"
    | "toolVersion"
    | "inputHash"
    | "resultStatus"
  > &
    Partial<Pick<ProvenanceRecord, "evidencePath" | "commitSha">>
): ProvenanceRecord {
  return {
    timestamp: new Date().toISOString(),
    reviewer: null,
    decision: null,
    ...params,
  };
}
