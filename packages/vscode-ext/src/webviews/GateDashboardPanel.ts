/**
 * Gate Dashboard — webview panel showing G1–G7 status for the active workspace.
 */
import * as fs from "fs";
import * as path from "path";
import * as vscode from "vscode";
import { GATE_DEFINITIONS, GateDefinition, GateId } from "@esd-ai/core";

interface GateStatus {
  id: GateId;
  label: string;
  status: "pass" | "fail" | "error" | "pending";
  summary: string;
  duration_ms?: number;
}

export class GateDashboardPanel {
  private static current: GateDashboardPanel | undefined;
  private readonly panel: vscode.WebviewPanel;
  private disposables: vscode.Disposable[] = [];

  static createOrShow(context: vscode.ExtensionContext): GateDashboardPanel {
    const column = vscode.window.activeTextEditor?.viewColumn ?? vscode.ViewColumn.One;
    if (GateDashboardPanel.current) {
      GateDashboardPanel.current.panel.reveal(column);
      return GateDashboardPanel.current;
    }
    const panel = vscode.window.createWebviewPanel(
      "esdGateDashboard",
      "ESD AI Gate Dashboard",
      column,
      { enableScripts: true, retainContextWhenHidden: true }
    );
    GateDashboardPanel.current = new GateDashboardPanel(panel, context);
    return GateDashboardPanel.current;
  }

  private constructor(panel: vscode.WebviewPanel, _context: vscode.ExtensionContext) {
    this.panel = panel;
    this.panel.onDidDispose(() => this.dispose(), null, this.disposables);
    this.panel.webview.onDidReceiveMessage(
      (msg) => this.handleMessage(msg),
      null,
      this.disposables
    );
    this.refresh();
  }

  refresh(): void {
    const gates = this.loadGateStatuses();
    this.panel.webview.html = this.buildHtml(gates);
  }

  updateGates(gates: Record<string, { status: string; summary?: string; duration_ms?: number }>): void {
    const statuses: GateStatus[] = Object.values(GATE_DEFINITIONS).map((def: GateDefinition) => {
      const raw = gates[def.id];
      return {
        id: def.id,
        label: def.displayName,
        status: (raw?.status as GateStatus["status"]) ?? "pending",
        summary: raw?.summary ?? "—",
        duration_ms: raw?.duration_ms,
      };
    });
    this.panel.webview.html = this.buildHtml(statuses);
  }

  private loadGateStatuses(): GateStatus[] {
    const workspace = vscode.workspace.workspaceFolders?.[0]?.uri.fsPath;
    const defaults: GateStatus[] = Object.values(GATE_DEFINITIONS).map((def: GateDefinition) => ({
      id: def.id,
      label: def.displayName,
      status: "pending" as const,
      summary: "Not yet run",
    }));

    if (!workspace) return defaults;

    const evidenceDir = path.join(workspace, "evidence");
    if (!fs.existsSync(evidenceDir)) return defaults;

    // Find the most recent provenance JSONL
    const reports = fs
      .readdirSync(evidenceDir)
      .filter((f) => f.startsWith("provenance-") && f.endsWith(".jsonl"))
      .sort()
      .reverse();

    if (reports.length === 0) return defaults;

    try {
      const lines = fs.readFileSync(path.join(evidenceDir, reports[0]), "utf-8").trim().split("\n");
      const last = JSON.parse(lines[lines.length - 1]);
      const gateResults: Record<string, { status: string; summary?: string }> = last.gate_results ?? {};
      return Object.values(GATE_DEFINITIONS).map((def: GateDefinition) => {
        const r = gateResults[def.id];
        return {
          id: def.id,
          label: def.displayName,
          status: (r?.status as GateStatus["status"]) ?? "pending",
          summary: r?.summary ?? "Not yet run",
        };
      });
    } catch {
      return defaults;
    }
  }

  private handleMessage(msg: { command: string }): void {
    if (msg.command === "refresh") {
      this.refresh();
    }
  }

  private buildHtml(gates: GateStatus[]): string {
    const rows = gates
      .map((g) => {
        const icon = g.status === "pass" ? "✅" : g.status === "fail" ? "❌" : g.status === "error" ? "💥" : "⏳";
        const cls = g.status;
        return `<tr class="${cls}">
          <td class="gate-id">${g.id}</td>
          <td>${icon}</td>
          <td class="gate-label">${g.label}</td>
          <td class="gate-summary">${escapeHtml(g.summary)}</td>
          <td>${g.duration_ms != null ? `${g.duration_ms} ms` : "—"}</td>
        </tr>`;
      })
      .join("\n");

    return /* html */ `<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline';">
<title>ESD AI Gate Dashboard</title>
<style>
  body { font-family: var(--vscode-font-family); color: var(--vscode-foreground); background: var(--vscode-editor-background); padding: 16px; }
  h2 { margin: 0 0 16px; font-size: 1.2rem; }
  table { border-collapse: collapse; width: 100%; }
  th, td { padding: 8px 12px; text-align: left; border-bottom: 1px solid var(--vscode-panel-border); }
  th { font-weight: 600; }
  .gate-id { font-weight: 700; width: 4rem; }
  .gate-label { width: 12rem; }
  .gate-summary { color: var(--vscode-descriptionForeground); }
  tr.pass   td { background: rgba(0,200,80,0.07); }
  tr.fail   td { background: rgba(240,50,50,0.07); }
  tr.error  td { background: rgba(240,160,0,0.10); }
  tr.pending td { opacity: 0.65; }
  button { margin-top: 16px; padding: 6px 14px; cursor: pointer;
           background: var(--vscode-button-background); color: var(--vscode-button-foreground);
           border: none; border-radius: 3px; }
  button:hover { background: var(--vscode-button-hoverBackground); }
</style>
</head>
<body>
<h2>ESD AI Gate Dashboard</h2>
<table>
  <thead><tr><th>Gate</th><th></th><th>Name</th><th>Summary</th><th>Duration</th></tr></thead>
  <tbody>${rows}</tbody>
</table>
<button onclick="vscode.postMessage({command:'refresh'})">↺ Refresh</button>
<script>
  const vscode = acquireVsCodeApi();
</script>
</body>
</html>`;
  }

  dispose(): void {
    GateDashboardPanel.current = undefined;
    this.panel.dispose();
    for (const d of this.disposables) d.dispose();
    this.disposables = [];
  }
}

function escapeHtml(s: string): string {
  return s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
}
