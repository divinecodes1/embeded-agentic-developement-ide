import { injectable } from "@theia/core/shared/inversify";
import * as fs from "node:fs";
import { parseModelProposal, parseModelReview, proposalInstructions, reviewInstructions,
  PROPOSAL_PHASES, PROPOSAL_PROMPT_VERSION, REVIEW_PROMPT_VERSION,
  AGENT_DEFINITIONS, assertToolAllowed, attemptBudget, bindingFor, definitionFor,
  escalationSummary, ASSIST_DEFINITIONS, assistDefinition, assistInstructions,
  summariseEvidence, ASSIST_PROMPT_VERSION,
  type AgentId, type AgentRunResult, type AssistKind,
  type ProposalPhase, type StagedProposal } from "@esd-ai/core";
import type { EsdService, ReviewResult } from "../common/esd-service";

interface OpenAiError { message?: string; type?: string; code?: string }

/** OpenAI explains every refusal in the body; the status alone is not actionable. */
export function openAiFailure(status: number, model: string, error?: OpenAiError): string {
  const detail = error?.message?.trim().replace(/\.$/, "");
  const suffix = detail ? `: ${detail}` : "";
  if (status === 429) {
    return error?.code === "insufficient_quota"
      ? "OpenAI has no quota left on this account" + suffix +
        ". Add credit or use another key — retrying will not help."
      : "OpenAI rate limit reached" + suffix + ". Wait for the limit to reset and try again.";
  }
  if (status === 401 || status === 403) {
    return `OpenAI rejected the API key (${status})${suffix}. Check OPENAI_API_KEY; a revoked or rotated key fails this way.`;
  }
  if (status === 404) return `OpenAI does not recognise the model "${model}"${suffix}. Set OPENAI_MODEL to a model this key can use.`;
  return `OpenAI request failed (${status})${suffix}`;
}

@injectable()
export class EsdServiceImpl implements EsdService {
  private busy = false;
  private id = 0;
  private root(): string {
    const value = process.env.ESD_WORKSPACE_ROOT;
    if (!value) throw new Error("Set ESD_WORKSPACE_ROOT for the web workspace");
    return fs.realpathSync(value);
  }
  async status(): Promise<{ workspace: string; model: string; configured: boolean }> {
    const model = process.env.OPENAI_MODEL ?? "gpt-6-astra";
    return { workspace: this.root(), model,
      configured: Boolean(process.env.OPENAI_API_KEY) };
  }
  private openaiConfig(): { apiKey: string; model: string; endpoint: URL } {
    const apiKey = process.env.OPENAI_API_KEY?.trim();
    if (!apiKey) throw new Error("Configure OPENAI_API_KEY to generate proposals");
    const model = process.env.OPENAI_MODEL?.trim() || "gpt-6-astra";
    const endpoint = new URL(process.env.OPENAI_BASE_URL ?? "https://api.openai.com/v1");
    if (endpoint.protocol !== "https:") throw new Error("OPENAI_BASE_URL must use HTTPS");
    endpoint.pathname = endpoint.pathname.replace(/\/+$/, "");
    return { apiKey, model, endpoint };
  }
  private async requestModel(config: { apiKey: string; model: string; endpoint: URL },
    instructions: string, request: unknown, attempt = 0): Promise<{ text: string; model: string }> {
    const response = await fetch(new URL("responses", `${config.endpoint.toString()}/`), {
      method: "POST", redirect: "error", signal: AbortSignal.timeout(300000),
      headers: { "Content-Type": "application/json", Authorization: `Bearer ${config.apiKey}` },
      body: JSON.stringify({ model: config.model, store: false, input: [
        { role: "system", content: instructions },
        { role: "user", content: JSON.stringify(request) }
      ] })
    });
    const raw = await response.json().catch(() => ({})) as {
      model?: string; output_text?: string; error?: OpenAiError;
      output?: Array<{ type?: string; content?: Array<{ type?: string; text?: string }> }>;
    };
    if (!response.ok) {
      // A rate limit clears on its own, so wait once and retry; a spent quota,
      // a bad key or an unknown model never will, so surface those immediately.
      if (response.status === 429 && raw.error?.code !== "insufficient_quota" && attempt < 2) {
        const after = Number(response.headers.get("retry-after"));
        const wait = Number.isFinite(after) && after > 0 ? Math.min(after, 60) * 1000 : 2000 * (attempt + 1);
        await new Promise(resolve => setTimeout(resolve, wait));
        return this.requestModel(config, instructions, request, attempt + 1);
      }
      throw new Error(openAiFailure(response.status, config.model, raw.error));
    }
    const text = raw.output_text ?? raw.output?.flatMap(item => item.content ?? [])
      .filter(item => item.type === "output_text").map(item => item.text ?? "").join("") ?? "";
    if (!text.trim()) throw new Error("OpenAI response did not contain proposal text");
    return { text, model: raw.model ?? config.model };
  }
  private async rpc(method: string, params: unknown, id?: number): Promise<Record<string, unknown>> {
    const endpoint = new URL(process.env.ESD_MCP_URL ?? "http://127.0.0.1:8090/mcp");
    if (!['https:', 'http:'].includes(endpoint.protocol)) throw new Error("Invalid MCP URL");
    const token = process.env.ESD_MCP_TOKEN_FILE ? fs.readFileSync(process.env.ESD_MCP_TOKEN_FILE, 'utf8').trim() : process.env.ESD_MCP_TOKEN;
    if (!token) throw new Error("MCP authentication token is not configured");
    const response = await fetch(endpoint, { method: 'POST', redirect: 'error',
      headers: { 'Content-Type': 'application/json', Accept: 'application/json, text/event-stream',
        Authorization: 'Bearer '+token, 'MCP-Protocol-Version': '2024-11-05' },
      body: JSON.stringify({ jsonrpc: '2.0', ...(id === undefined ? {} : { id }), method, params }),
      signal: AbortSignal.timeout(360000) });
    if (!response.ok) throw new Error(`MCP request failed (${response.status})`);
    if (response.status === 202 || id === undefined) return {};
    const data = await response.json() as Record<string, unknown>;
    if (data.error) throw new Error('MCP protocol error: '+JSON.stringify(data.error));
    return data;
  }
  private async tool(name: string, args: Record<string, unknown>): Promise<Record<string, unknown>> {
    await this.rpc('initialize', { protocolVersion: '2024-11-05', capabilities: {}, clientInfo: { name: 'esd-theia', version: '0.1.0' } }, ++this.id);
    await this.rpc('notifications/initialized', {});
    const data = await this.rpc('tools/call', { name, arguments: { ...args, workspace: this.root() } }, ++this.id);
    const result = data.result as { isError?: boolean; content?: Array<{ type: string; text?: string }> };
    const text = result?.content?.filter(c => c.type === 'text').map(c => c.text ?? '').join('\n');
    if (result?.isError || !text) throw new Error(text || 'Empty MCP response');
    return JSON.parse(text) as Record<string, unknown>;
  }
  async gates(profile: 'M1' | 'M3'): Promise<Record<string, unknown>> {
    if (!['M1','M3'].includes(profile)) throw new Error('Invalid milestone');
    return this.tool('pipeline__run_gates', { profile, stop_on_failure: false });
  }
  async trace(): Promise<Record<string, unknown>> {
    return this.tool('trace__gap_report', { rules: ['R1','R2','R3','R4'] });
  }
  /**
   * Read-only review (SWE.4). It stages nothing and runs no gate, so it holds no
   * lock and cannot alter the workspace. `code` context carries src/ plus needs/,
   * which is what a review has to judge against.
   */
  async review(prompt: string): Promise<ReviewResult> {
    if (!prompt.trim() || prompt.length > 20000) throw new Error('Invalid review request');
    const config = this.openaiConfig();
    const context = await this.tool('pipeline__collect_context', { phase: 'code' });
    if (context.status !== 'pass') throw new Error(String(context.summary));
    const generated = await this.requestModel(config, reviewInstructions(),
      { request: prompt, context });
    const parsed = parseModelReview(generated.text);
    return { ...parsed, model: config.model, modelVersion: generated.model,
      promptId: REVIEW_PROMPT_VERSION, sourceHash: String(context.sourceHash),
      reviewer: null, decision: null };
  }
  async propose(phase: ProposalPhase, prompt: string): Promise<StagedProposal> {
    return (await this.runProposal(phase, prompt, 5)).staged;
  }
  /**
   * Shared proposal loop. `maxAttempts` is the agent's declared retry limit, and
   * `attempts` is reported so a caller can tell a first-try pass from a run that
   * used up its whole budget.
   */
  private async runProposal(phase: ProposalPhase, prompt: string, maxAttempts: number,
    seed?: { instructions: string; evidence: string; promptId: string }):
    Promise<{ staged: StagedProposal; attempts: number }> {
    if (!PROPOSAL_PHASES.includes(phase) || !prompt.trim() || prompt.length > 20000) throw new Error('Invalid proposal request');
    if (this.busy) throw new Error('A proposal is already running for this workspace');
    const config = this.openaiConfig();
    this.busy = true;
    try {
      const context = await this.tool('pipeline__collect_context', { phase });
      if (context.status !== 'pass') throw new Error(String(context.summary));
      let feedback = '';
      let staged: StagedProposal | undefined;
      let attempts = 0;
      for (let attempt = 0; attempt < maxAttempts; attempt++) {
        attempts = attempt + 1;
        const generated = await this.requestModel(config,
          proposalInstructions(phase) + (seed ? '\n' + seed.instructions : ''),
          { request: prompt, context, gateFeedback: feedback,
            ...(seed ? { measuredEvidence: seed.evidence } : {}) });
        const proposal = parseModelProposal(generated.text);
        staged = await this.tool('pipeline__stage_changes', { phase, changes: proposal.changes, model: config.model,
          model_version: generated.model, prompt_id: seed?.promptId ?? PROPOSAL_PROMPT_VERSION,
          expected_source_hash: context.sourceHash }) as unknown as StagedProposal;
        if (!staged.id) throw new Error(staged.summary);
        const verified = await this.tool('pipeline__verify_changes', { proposal_id: staged.id });
        if (verified.status === 'pass') return { staged: verified as unknown as StagedProposal, attempts };
        if (verified.status === 'error' || !verified.gates) throw new Error(String(verified.summary));
        staged = verified as unknown as StagedProposal;
        feedback = JSON.stringify({ previous: proposal, results: verified.gates });
      }
      return { staged: staged!, attempts };
    } finally { this.busy = false; }
  }

  /**
   * Single tool call made on an agent's behalf. Every agent-directed tool call
   * goes through here so the allow-list in AGENT_DEFINITIONS is enforced rather
   * than merely documented. The tool name may originate from model output, so it
   * is checked before the request is built, never after.
   */
  async agentTool(agent: AgentId, tool: string, args: Record<string, unknown> = {}):
    Promise<Record<string, unknown>> {
    assertToolAllowed(agent, tool);
    return this.tool(tool, args);
  }

  async agents(): Promise<AgentRunResult[]> {
    return Object.values(AGENT_DEFINITIONS).map(definition => ({
      agent: definition.id, displayName: definition.displayName, phase: definition.phase,
      output: bindingFor(definition.id).output, status: 'pass' as const,
      summary: definition.command + ' — ' + bindingFor(definition.id).output,
      attempts: 0, maxRetries: definition.maxRetries, requiredGates: definition.requiredGates,
      reviewer: null, decision: null,
    }));
  }

  async assists(): Promise<Array<{ kind: AssistKind; displayName: string;
    description: string; phase: string | null }>> {
    return Object.values(ASSIST_DEFINITIONS).map(d => ({
      kind: d.kind, displayName: d.displayName, description: d.description, phase: d.phase }));
  }

  /**
   * Evidence-seeded assistance. The deterministic tool runs first and its real
   * output is handed to the model, so the proposal addresses measured findings
   * rather than guessed ones. The evidence call goes through agentTool, so the
   * owning agent's allow-list still applies.
   */
  async assist(kind: AssistKind, prompt: string, phase?: ProposalPhase): Promise<AgentRunResult> {
    const definition = assistDefinition(kind);
    if (prompt.length > 20000) throw new Error('Invalid assist request');
    const target = definition.phase ?? phase;
    if (!target) throw new Error(`${definition.displayName} needs a target phase`);
    if (definition.phase && phase && phase !== definition.phase) {
      throw new Error(`${definition.displayName} always writes the ${definition.phase} phase`);
    }
    const evidence = await this.agentTool(definition.agent, definition.evidenceTool,
      await this.evidenceArgs(definition.evidenceTool));
    const { staged, attempts } = await this.runProposal(target,
      prompt.trim() || definition.description, attemptBudget(definition.agent),
      { instructions: assistInstructions(kind), evidence: summariseEvidence(evidence),
        promptId: ASSIST_PROMPT_VERSION });
    const agentDefinition = definitionFor(definition.agent);
    const exhausted = staged.status !== 'pass' && attempts >= attemptBudget(definition.agent);
    return {
      agent: definition.agent, displayName: definition.displayName,
      phase: target, output: 'proposal',
      status: exhausted ? 'escalated' : staged.status === 'pass' ? 'pass' : 'fail',
      summary: exhausted
        ? escalationSummary(definition.agent, attempts, staged.gates)
        : staged.summary,
      attempts, maxRetries: agentDefinition.maxRetries,
      requiredGates: agentDefinition.requiredGates, gates: staged.gates,
      proposalId: staged.id, patchPath: staged.patchPath,
      files: staged.files?.map(f => f.path), reviewer: null, decision: null,
    };
  }

  /** Arguments each evidence tool needs; misra_check requires an explicit file list. */
  private async evidenceArgs(tool: string): Promise<Record<string, unknown>> {
    if (tool === 'analyze__misra_check') {
      const context = await this.tool('pipeline__collect_context', { phase: 'code' });
      const files = (context.files as Array<{ path: string }> ?? [])
        .map(f => f.path).filter(path => path.startsWith('src/') && path.endsWith('.c'));
      if (!files.length) throw new Error('No C sources found to analyse');
      return { files };
    }
    if (tool === 'trace__gap_report') return { rules: ['R1', 'R2', 'R3', 'R4'] };
    return {};
  }
  /**
   * Execute one of the declared agents. The agent's own definition supplies its
   * phase, retry budget and required gates; nothing here is hardcoded per agent,
   * so adding an agent to AGENT_DEFINITIONS makes it runnable.
   */
  async runAgent(agent: AgentId, prompt: string): Promise<AgentRunResult> {
    const definition = definitionFor(agent);
    const binding = bindingFor(agent);
    const base = {
      agent, displayName: definition.displayName, phase: definition.phase,
      output: binding.output, maxRetries: definition.maxRetries,
      requiredGates: definition.requiredGates, reviewer: null as null, decision: null as null,
    };

    if (binding.output === 'audit') {
      // The auditor's only job is the deterministic trace report; no model call.
      const report = await this.agentTool(agent, 'trace__gap_report',
        { rules: ['R1', 'R2', 'R3', 'R4'] });
      return { ...base, attempts: 1,
        status: report.status === 'pass' ? 'pass' : 'fail',
        summary: String(report.summary ?? ''),
        violations: (report.violations ?? []) as unknown[] };
    }

    if (binding.output === 'review') {
      const result = await this.review(prompt);
      // A review never passes or fails a gate; it reports. Findings of any
      // severity still leave the verdict to a human.
      return { ...base, attempts: 1, status: 'pass',
        summary: result.summary, findings: result.findings };
    }

    const { staged, attempts } = await this.runProposal(
      binding.phase!, prompt, attemptBudget(agent));
    const gates = staged.gates;
    const exhausted = staged.status !== 'pass' && attempts >= attemptBudget(agent);
    // Declared requiredGates can exceed what verification is able to run here:
    // G6 needs a simulation scenario and HIL needs hardware, neither of which a
    // --network none sandbox has. Say so rather than implying they passed.
    const notRun = definition.requiredGates.filter(gid => !(gid in (gates ?? {})));
    const caveat = notRun.length
      ? ' Declared gate(s) not run in this environment: ' + notRun.join(', ') + '.'
      : '';
    return { ...base, attempts,
      status: exhausted ? 'escalated' : staged.status === 'pass' ? 'pass' : 'fail',
      summary: (exhausted ? escalationSummary(agent, attempts, gates) : staged.summary) + caveat,
      gates, proposalId: staged.id, patchPath: staged.patchPath,
      files: staged.files?.map(f => f.path) };
  }
}
