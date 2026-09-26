/**
 * ESD AI VS Code Extension — entry point.
 * Activates the @esd chat participant and registers commands.
 */
import * as vscode from "vscode";
import { EsdChatParticipant } from "./participants/esdParticipant";
import { GateDashboardPanel } from "./webviews/GateDashboardPanel";
import { GateTreeProvider } from "./views/GateTreeProvider";
import { McpClientPool } from "./mcpClient";

let participant: EsdChatParticipant | undefined;
let treeProvider: GateTreeProvider | undefined;
let mcpPool: McpClientPool | undefined;

export function activate(context: vscode.ExtensionContext): void {
  console.log("ESD AI extension activating...");

  const workspaceRoot = vscode.workspace.workspaceFolders?.[0]?.uri.fsPath ?? "";

  // MCP client pool — shared across commands and the chat participant
  mcpPool = new McpClientPool(context);

  // Gate tree view in the sidebar ("esd-ai.gateView" contributes point)
  treeProvider = new GateTreeProvider(workspaceRoot);
  context.subscriptions.push(
    vscode.window.registerTreeDataProvider("esd-ai.gateView", treeProvider)
  );

  // Register the @esd chat participant
  participant = new EsdChatParticipant(context);
  participant.register();

  // ── Command: show gate dashboard webview ────────────────────────────────────
  context.subscriptions.push(
    vscode.commands.registerCommand("esd-ai.showGateDashboard", () => {
      GateDashboardPanel.createOrShow(context);
    })
  );

  // ── Command: show trace explorer (reuses dashboard for now) ─────────────────
  context.subscriptions.push(
    vscode.commands.registerCommand("esd-ai.showTraceExplorer", async () => {
      if (!workspaceRoot) {
        vscode.window.showWarningMessage("ESD AI: No workspace folder open.");
        return;
      }
      const panel = GateDashboardPanel.createOrShow(context);
      try {
        const client = mcpPool!.get("esd_mcp_trace");
        const raw = await client.callTool("gap_report", { workspace: workspaceRoot });
        const result = JSON.parse(raw) as {
          status: string;
          violations?: Array<{ rule: string; message: string }>;
          summary?: string;
        };
        panel.updateGates({
          G7: { status: result.status, summary: result.summary ?? `${result.violations?.length ?? 0} violation(s)` },
        });
      } catch (err) {
        vscode.window.showErrorMessage(`Trace gap report failed: ${err}`);
      }
    })
  );

  // ── Command: run all gates (G1–G7) ──────────────────────────────────────────
  context.subscriptions.push(
    vscode.commands.registerCommand("esd-ai.runAllGates", async () => {
      if (!workspaceRoot) {
        vscode.window.showWarningMessage("ESD AI: No workspace folder open.");
        return;
      }

      const panel = GateDashboardPanel.createOrShow(context);
      await vscode.window.withProgress(
        {
          location: vscode.ProgressLocation.Notification,
          title: "ESD AI: Running gate pipeline G1–G7",
          cancellable: false,
        },
        async (progress) => {
          const gateOrder: Array<{ gate: string; server: string; tool: string; args: Record<string, unknown> }> = [
            { gate: "G1", server: "esd_mcp_build",    tool: "build",          args: {} },
            { gate: "G2", server: "esd_mcp_analyze",  tool: "misra_check",    args: {} },
            { gate: "G3", server: "esd_mcp_test",     tool: "run_unit_tests", args: {} },
            { gate: "G4", server: "esd_mcp_coverage", tool: "report",         args: {} },
            { gate: "G6", server: "esd_mcp_sim",      tool: "run_simulation", args: {} },
            { gate: "G7", server: "esd_mcp_trace",    tool: "gap_report",     args: {} },
          ];

          const gateResults: Record<string, { status: string; summary?: string; duration_ms?: number }> = {};
          let failed = false;

          for (const { gate, server, tool, args } of gateOrder) {
            progress.report({ message: `${gate} …` });
            const t0 = Date.now();
            try {
              const client = mcpPool!.get(server);
              const raw = await client.callTool(tool, { workspace: workspaceRoot, ...args });
              const result = JSON.parse(raw) as { status: string; summary?: string };
              const duration_ms = Date.now() - t0;
              gateResults[gate] = { status: result.status, summary: result.summary, duration_ms };
              if (result.status !== "pass") failed = true;
            } catch (err) {
              gateResults[gate] = { status: "error", summary: String(err) };
              failed = true;
            }
            panel.updateGates(gateResults);
            treeProvider?.updateGates(gateResults);
          }

          if (failed) {
            vscode.window.showWarningMessage("ESD AI: Some gates failed — see Gate Dashboard for details.");
          } else {
            vscode.window.showInformationMessage("ESD AI: All gates passed ✅");
          }
        }
      );
    })
  );

  console.log("ESD AI extension active.");
}

export function deactivate(): void {
  participant = undefined;
  mcpPool?.disposeAll();
  mcpPool = undefined;
}
