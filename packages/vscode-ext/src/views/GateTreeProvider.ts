/**
 * Gate Tree Provider — populates the "esd-ai.gateView" sidebar tree view
 * with the current G1–G7 gate status loaded from evidence/.
 */
import * as fs from "fs";
import * as path from "path";
import * as vscode from "vscode";
import { GATE_DEFINITIONS, GateDefinition, GateId } from "@esd-ai/core";

type GateStatus = "pass" | "fail" | "error" | "pending";

export class GateTreeItem extends vscode.TreeItem {
  constructor(
    public readonly gateId: GateId,
    public readonly label: string,
    public readonly status: GateStatus,
    public readonly summary: string
  ) {
    super(label, vscode.TreeItemCollapsibleState.None);
    this.description = summary;
    this.tooltip = `${gateId}: ${summary}`;
    this.iconPath = GateTreeItem.iconFor(status);
    this.contextValue = `gate-${status}`;
  }

  private static iconFor(status: GateStatus): vscode.ThemeIcon {
    switch (status) {
      case "pass":    return new vscode.ThemeIcon("pass", new vscode.ThemeColor("testing.iconPassed"));
      case "fail":    return new vscode.ThemeIcon("error", new vscode.ThemeColor("testing.iconFailed"));
      case "error":   return new vscode.ThemeIcon("warning", new vscode.ThemeColor("editorWarning.foreground"));
      case "pending": return new vscode.ThemeIcon("circle-outline");
    }
  }
}

export class GateTreeProvider implements vscode.TreeDataProvider<GateTreeItem> {
  private _onDidChangeTreeData = new vscode.EventEmitter<GateTreeItem | undefined | void>();
  readonly onDidChangeTreeData = this._onDidChangeTreeData.event;

  private gateStatuses: Map<GateId, { status: GateStatus; summary: string }> = new Map();

  constructor(private readonly workspaceRoot: string) {
    this.loadFromEvidence();
  }

  refresh(): void {
    this.loadFromEvidence();
    this._onDidChangeTreeData.fire();
  }

  updateGates(gates: Record<string, { status: string; summary?: string }>): void {
    for (const def of Object.values(GATE_DEFINITIONS) as GateDefinition[]) {
      const raw = gates[def.id];
      this.gateStatuses.set(def.id, {
        status: (raw?.status as GateStatus) ?? "pending",
        summary: raw?.summary ?? "—",
      });
    }
    this._onDidChangeTreeData.fire();
  }

  getTreeItem(element: GateTreeItem): vscode.TreeItem {
    return element;
  }

  getChildren(): GateTreeItem[] {
    return (Object.values(GATE_DEFINITIONS) as GateDefinition[]).map((def) => {
      const s = this.gateStatuses.get(def.id) ?? { status: "pending" as GateStatus, summary: "Not yet run" };
      return new GateTreeItem(def.id, `${def.id} — ${def.displayName}`, s.status, s.summary);
    });
  }

  private loadFromEvidence(): void {
    const evidenceDir = path.join(this.workspaceRoot, "evidence");
    if (!fs.existsSync(evidenceDir)) {
      for (const def of Object.values(GATE_DEFINITIONS) as GateDefinition[]) {
        this.gateStatuses.set(def.id, { status: "pending", summary: "Not yet run" });
      }
      return;
    }
    const reports = fs
      .readdirSync(evidenceDir)
      .filter((f) => f.startsWith("provenance-") && f.endsWith(".jsonl"))
      .sort()
      .reverse();

    if (reports.length === 0) return;

    try {
      const lines = fs.readFileSync(path.join(evidenceDir, reports[0]), "utf-8").trim().split("\n");
      const last = JSON.parse(lines[lines.length - 1]);
      const gateResults: Record<string, { status: string; summary?: string }> = last.gate_results ?? {};
      for (const def of Object.values(GATE_DEFINITIONS) as GateDefinition[]) {
        const r = gateResults[def.id];
        this.gateStatuses.set(def.id, {
          status: (r?.status as GateStatus) ?? "pending",
          summary: r?.summary ?? "Not yet run",
        });
      }
    } catch {
      // leave statuses as pending if parse fails
    }
  }
}
