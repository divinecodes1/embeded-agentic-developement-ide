/** Thin interactive host: proposal generation and the shared deterministic pipeline. */
import * as vscode from "vscode";
import { type ProposalPhase } from "@esd-ai/core";
import { McpClientPool } from "../mcpClient";
import { ProposalWorkflow } from "../proposalWorkflow";
import { showTraceExplorer } from "../webviews/TraceExplorerPanel";
const GENERATORS = new Set(["code","unittest","swrq","swa","design"]);

export class EsdChatParticipant {
  private readonly workflow: ProposalWorkflow;
  constructor(private readonly context: vscode.ExtensionContext, private readonly pool: McpClientPool) {
    this.workflow = new ProposalWorkflow(context, pool);
  }
  register(): void {
    if (!vscode.chat?.createChatParticipant) return;
    const participant = vscode.chat.createChatParticipant("esd-ai.esd", this.handle.bind(this));
    participant.iconPath = new vscode.ThemeIcon("shield");
    this.context.subscriptions.push(participant);
  }
  private async handle(request: vscode.ChatRequest, _context: vscode.ChatContext,
                       stream: vscode.ChatResponseStream, token: vscode.CancellationToken): Promise<void> {
    const workspace = vscode.workspace.workspaceFolders?.[0]?.uri.fsPath;
    const command = request.command ?? "";
    try {
      if (!workspace) throw new Error("Open the embedded project folder before running ESD tools");
      if (!vscode.workspace.isTrusted) throw new Error("Workspace trust is required");
      if (GENERATORS.has(command) && request.prompt.trim()) {
        await this.workflow.generate(request, command as ProposalPhase, workspace, stream, token);
        return;
      }
      const abort = new AbortController();
      const subscription = token.onCancellationRequested(() => abort.abort());
      try {
        if (command === "trace") {
          await showTraceExplorer(this.pool, workspace);
          stream.markdown("Trace Explorer opened. It reports exactly which rules were checked.\n");
        } else if (["swrq","swa","design"].includes(command)) {
          const raw = await this.pool.get("esd_mcp_reqs").callTool("parse_needs", { workspace }, abort.signal);
          const graph = JSON.parse(raw) as { needs: Array<{ id: string; title: string; type: string; status: string }> };
          const type = ({ swrq: "SWRQ", swa: "SWA", design: "DD" } as Record<string,string>)[command];
          for (const item of graph.needs.filter(n => n.type === type)) {
            stream.markdown(`- **${item.id}** — ${item.title} (${item.status})\n`);
          }
          stream.markdown("\nInclude a request to generate and verify a proposed change.\n");
        } else if (["code","review","unittest","qtest","itest","gates"].includes(command)) {
          const profile = command === "qtest" || command === "itest" ? "full" : "M1";
          const selection: Record<string,string[]> = { code: ["G1","G2"], review: ["G1","G2"],
            unittest: ["G3","G4"], itest: ["G1","G6"] };
          stream.progress("Running the deterministic verification pipeline");
          const raw = await this.pool.get("esd_mcp_pipeline").callTool(command === "gates" ? "read_status" : "run_gates",
            command === "gates" ? { workspace } : { workspace, profile, active_gates: selection[command], stop_on_failure: true }, abort.signal);
          const result = JSON.parse(raw) as { status: string; summary?: string; gates?: Record<string,{ status: string; summary?: string }> };
          stream.markdown(`**Verification: ${result.status}**\n\n`);
          if (result.summary) stream.markdown(result.summary+"\n\n");
          for (const [id, gate] of Object.entries(result.gates ?? {})) stream.markdown(`- **${id}: ${gate.status}** — ${gate.summary ?? ""}\n`);
          stream.markdown("\nPassing checks produce evidence for human review; they do not approve a baseline.\n");
        } else {
          stream.markdown("Use /code, /unittest, /swrq, /swa or /design with a request to prepare a verified proposal. Use /review for build and analysis, /trace for linked artifacts, and /gates for the latest evidence.\n");
        }
      } finally { subscription.dispose(); }
    } catch (error) {
      stream.markdown(`Unable to complete this request: ${String(error)}\n`);
    }
  }
}
