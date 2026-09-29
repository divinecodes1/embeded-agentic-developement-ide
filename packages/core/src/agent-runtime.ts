/**
 * Host-neutral agent runtime. Turns the static AGENT_DEFINITIONS into something
 * executable: it resolves each agent's tool allow-list to real gateway tool
 * names, refuses anything outside it, and caps repair attempts.
 *
 * AGENTS.md constraints this enforces mechanically:
 *   rule 3 (least privilege) — assertToolAllowed refuses unlisted tools
 *   rule 6 (retry limit)     — attemptBudget caps repairs, then escalates
 *   rule 2 (no self-approval) — every result carries reviewer/decision null
 */
import { AGENT_DEFINITIONS, type AgentDefinition, type AgentId, type GateId } from "./agents";
import type { ProposalPhase } from "./proposals";

/** What an agent produces. Read-only agents never stage files. */
export type AgentOutput = "proposal" | "review" | "audit";

export interface AgentBinding {
  output: AgentOutput;
  /** Set only when output is "proposal". */
  phase?: ProposalPhase;
}

/**
 * Each agent's effect on the workspace. Kept separate from AGENT_DEFINITIONS so
 * the definitions stay declarative config, and exhaustive over AgentId so a new
 * agent cannot be added without deciding what it is allowed to produce.
 */
export const AGENT_BINDINGS: Record<AgentId, AgentBinding> = {
  "req-extractor": { output: "proposal", phase: "swrq" },
  architect: { output: "proposal", phase: "swa" },
  designer: { output: "proposal", phase: "design" },
  coder: { output: "proposal", phase: "code" },
  "unit-tester": { output: "proposal", phase: "unittest" },
  integrator: { output: "proposal", phase: "itest" },
  qualifier: { output: "proposal", phase: "qtest" },
  reviewer: { output: "review" },
  "trace-auditor": { output: "audit" },
};

/**
 * AGENT_DEFINITIONS name tools as "esd-mcp-<domain>:<tool>"; the HTTP gateway
 * publishes them as "<domain>__<tool>". Without this translation an allow-list
 * can never match a real call, so least privilege would silently not apply.
 */
export function gatewayToolName(ref: string): string {
  const match = /^esd-mcp-([a-z]+):([a-z_]+)$/u.exec(ref);
  if (!match) throw new Error(`Malformed MCP tool reference: ${ref}`);
  return `${match[1]}__${match[2]}`;
}

/** Tools this agent may call, in gateway naming. */
export function allowedGatewayTools(id: AgentId): ReadonlySet<string> {
  return new Set(definitionFor(id).allowedTools.map(gatewayToolName));
}

export function definitionFor(id: AgentId): AgentDefinition {
  const definition = AGENT_DEFINITIONS[id];
  if (!definition) throw new Error(`Unknown agent: ${id}`);
  return definition;
}

export function bindingFor(id: AgentId): AgentBinding {
  const binding = AGENT_BINDINGS[id];
  if (!binding) throw new Error(`Unknown agent: ${id}`);
  return binding;
}

/** Resolve a chat-style command such as "/code" to its agent. */
export function agentForCommand(command: string): AgentId {
  const wanted = command.startsWith("/") ? command : `/${command}`;
  for (const definition of Object.values(AGENT_DEFINITIONS)) {
    if (definition.command === wanted) return definition.id;
  }
  throw new Error(`No agent handles ${wanted}`);
}

/**
 * Throws unless the agent is allowed this tool. Call it on every tool invocation
 * an agent makes, including ones chosen by a model, and never skip it when the
 * caller looks trustworthy: the tool name may come from model output.
 */
export function assertToolAllowed(id: AgentId, gatewayTool: string): void {
  if (!allowedGatewayTools(id).has(gatewayTool)) {
    throw new Error(
      `Agent ${id} is not permitted to call ${gatewayTool}. ` +
      `Allowed: ${[...allowedGatewayTools(id)].sort().join(", ")}`);
  }
}

/** Repair attempts this agent gets before it must escalate (AGENTS.md rule 6). */
export function attemptBudget(id: AgentId): number {
  const { maxRetries } = definitionFor(id);
  if (!Number.isInteger(maxRetries) || maxRetries < 1 || maxRetries > 5) {
    throw new Error(`Agent ${id} declares an out-of-range retry limit: ${maxRetries}`);
  }
  return maxRetries;
}

export interface AgentRunResult {
  agent: AgentId;
  displayName: string;
  phase: string;
  output: AgentOutput;
  /** "pass" | "fail" | "escalated" — never "approved": agents cannot approve. */
  status: "pass" | "fail" | "escalated";
  summary: string;
  attempts: number;
  maxRetries: number;
  requiredGates: GateId[];
  gates?: Record<string, { status: string; summary?: string }>;
  /** Present for proposal agents that staged something. */
  proposalId?: string;
  patchPath?: string;
  files?: string[];
  /** Present for the reviewer. */
  findings?: unknown[];
  /** Present for the trace auditor. */
  violations?: unknown[];
  reviewer: null;
  decision: null;
}

/**
 * Escalation message for a budget-exhausted agent. AGENTS.md rule 6 requires a
 * detailed failure summary, so the last gate results travel with it.
 */
export function escalationSummary(id: AgentId, attempts: number,
  gates?: Record<string, { status: string; summary?: string }>): string {
  const failed = Object.entries(gates ?? {})
    .filter(([, gate]) => gate.status !== "pass")
    .map(([gid, gate]) => `${gid}: ${gate.summary ?? gate.status}`);
  return `Agent ${id} exhausted ${attempts} of ${attemptBudget(id)} attempts and is escalating to a human reviewer. `
    + (failed.length ? `Unresolved: ${failed.join("; ")}` : "No gate results were produced.");
}
