import type { ProposalPhase, StagedProposal } from "@esd-ai/core";
export const ESD_SERVICE_PATH = "/services/esd-ai";
export const EsdService = Symbol("EsdService");
export interface EsdService {
  status(): Promise<{ workspace: string; model: string; configured: boolean }>;
  gates(profile: "M1" | "M3"): Promise<Record<string, unknown>>;
  trace(): Promise<Record<string, unknown>>;
  propose(phase: ProposalPhase, prompt: string): Promise<StagedProposal>;
}
