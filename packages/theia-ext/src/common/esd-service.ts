import type { AgentId, AgentRunResult, AssistKind, ModelReview, ProposalPhase,
  StagedProposal } from "@esd-ai/core";
export const ESD_SERVICE_PATH = "/services/esd-ai";
export const EsdService = Symbol("EsdService");

export interface ReviewResult extends ModelReview {
  model: string;
  modelVersion: string;
  promptId: string;
  sourceHash: string;
  /** A review never decides a verdict; a human does. */
  reviewer: null;
  decision: null;
}

export interface EsdService {
  status(): Promise<{ workspace: string; model: string; configured: boolean }>;
  gates(profile: "M1" | "M3"): Promise<Record<string, unknown>>;
  trace(): Promise<Record<string, unknown>>;
  propose(phase: ProposalPhase, prompt: string): Promise<StagedProposal>;
  review(prompt: string): Promise<ReviewResult>;
  /** The declared agents, for a picker. */
  agents(): Promise<AgentRunResult[]>;
  /** Run one agent under its own phase, retry budget and tool allow-list. */
  runAgent(agent: AgentId, prompt: string): Promise<AgentRunResult>;
  /** One tool call on an agent's behalf, refused unless its allow-list permits it. */
  agentTool(agent: AgentId, tool: string, args?: Record<string, unknown>):
    Promise<Record<string, unknown>>;
  /** The evidence-seeded assist capabilities. */
  assists(): Promise<Array<{ kind: AssistKind; displayName: string;
    description: string; phase: string | null }>>;
  /** Gather real tool evidence, then propose a change that addresses it. */
  assist(kind: AssistKind, prompt: string, phase?: ProposalPhase): Promise<AgentRunResult>;
}
