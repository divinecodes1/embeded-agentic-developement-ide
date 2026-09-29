/** VS Code host wiring; all gate logic lives in the shared MCP pipeline. */
import * as vscode from "vscode";
import { EsdChatParticipant } from "./participants/esdParticipant";
import { GateDashboardPanel } from "./webviews/GateDashboardPanel";
import { showTraceExplorer } from "./webviews/TraceExplorerPanel";
import { GateTreeProvider } from "./views/GateTreeProvider";
import { McpClientPool } from "./mcpClient";

let pool: McpClientPool | undefined;
export function activate(context: vscode.ExtensionContext): void {
  pool = new McpClientPool(context);
  const workspace = (): string => {
    const root = vscode.workspace.workspaceFolders?.[0]?.uri.fsPath;
    if (!root) throw new Error("Open a project workspace first");
    if (!vscode.workspace.isTrusted) throw new Error("Trust the workspace before running development tools");
    return root;
  };
  const tree = new GateTreeProvider(vscode.workspace.workspaceFolders?.[0]?.uri.fsPath ?? "");
  context.subscriptions.push(vscode.window.registerTreeDataProvider("esd-ai.gateView",tree));
  new EsdChatParticipant(context,pool).register();
  void vscode.commands.executeCommand("setContext","esd-ai.active",true);
  context.subscriptions.push(vscode.commands.registerCommand("esd-ai.showGateDashboard",()=>GateDashboardPanel.createOrShow(context)));
  context.subscriptions.push(vscode.commands.registerCommand("esd-ai.showTraceExplorer",async()=>{
    try { await showTraceExplorer(pool!,workspace()); }
    catch(error) { void vscode.window.showErrorMessage(String(error)); }
  }));
  context.subscriptions.push(vscode.commands.registerCommand("esd-ai.runAllGates",async()=>{
    try {
      const ws = workspace();
      const profile = await vscode.window.showQuickPick(["M1","M3","full"],{ placeHolder: "Select the complete verification profile" });
      if (!profile) return;
      const panel = GateDashboardPanel.createOrShow(context);
      await vscode.window.withProgress({ location: vscode.ProgressLocation.Notification, title: "ESD AI verification", cancellable: true },
        async(_progress,token)=>{
          const abort = new AbortController();
          const cancellation = token.onCancellationRequested(()=>abort.abort());
          try {
            const raw = await pool!.get("esd_mcp_pipeline",ws).callTool("run_gates",{ workspace: ws, profile, stop_on_failure: false },abort.signal);
            const result = JSON.parse(raw) as { status: string; gates: Record<string,{ status: string; summary?: string; duration_ms?: number }> };
            panel.updateGates(result.gates); tree.updateGates(result.gates);
            if(result.status === "pass") void vscode.window.showInformationMessage("Required checks passed. Human review remains pending.");
            else void vscode.window.showWarningMessage("Verification is incomplete or failed. See the gate evidence.");
          } finally { cancellation.dispose(); }
        });
    } catch(error) { void vscode.window.showErrorMessage(String(error)); }
  }));
  const watcher = vscode.workspace.createFileSystemWatcher("**/evidence/pipeline-latest.json");
  context.subscriptions.push(watcher,watcher.onDidChange(()=>tree.refresh()),watcher.onDidCreate(()=>tree.refresh()),
    vscode.workspace.onDidChangeWorkspaceFolders(()=>{ pool?.disposeAll(); tree.refresh(); }));
}
export function deactivate(): void { pool?.disposeAll(); pool=undefined; }
