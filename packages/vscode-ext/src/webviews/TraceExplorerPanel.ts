import * as vscode from 'vscode';
import * as path from 'node:path';
import * as fs from 'node:fs';
import { McpClientPool } from '../mcpClient';
const escape = (s: unknown): string => String(s ?? '').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');

export async function showTraceExplorer(pool: McpClientPool, workspace: string): Promise<void> {
  const client = pool.get('esd_mcp_trace', workspace);
  const report = JSON.parse(await client.callTool('gap_report', { workspace, rules: ['R1','R2','R3','R4'] })) as {
    summary: string; rules_checked: string[]; violations: Array<{ item_id: string; rule: string; message: string }>;
  };
  const matrix = JSON.parse(await client.callTool('matrix_export', { workspace })) as Record<string, {
    id: string; type: string; title: string; status: string; file?: string; line?: number; links: Record<string,string[]>;
  }>;
  const panel = vscode.window.createWebviewPanel('esdTraceExplorer','ESD AI Trace Explorer',vscode.ViewColumn.One,{ enableScripts: false });
  const rows = Object.values(matrix).map(n => {
    const issues = report.violations.filter(v => v.item_id === n.id);
    const links = Object.entries(n.links).map(([kind,ids]) => `${escape(kind)}: ${ids.map(id => `<a href="#${escape(id)}">${escape(id)}</a>`).join(', ')}`).join('<br>');
    return `<tr id="${escape(n.id)}"><td><b>${escape(n.id)}</b><br>${escape(n.type)}</td><td>${escape(n.title)}</td><td>${escape(n.status)}</td><td>${links}</td><td>${issues.map(v=>`${escape(v.rule)}: ${escape(v.message)}`).join('<br>') || 'No findings in checked rules'}</td></tr>`;
  }).join('');
  panel.webview.html = `<!doctype html><html><head><meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'"><style>body{font-family:var(--vscode-font-family);padding:20px;color:var(--vscode-foreground)}table{border-collapse:collapse;width:100%}td,th{padding:10px;text-align:left;border-bottom:1px solid var(--vscode-panel-border);vertical-align:top}a{color:var(--vscode-textLink-foreground)}tr:target{background:var(--vscode-editor-selectionBackground)}</style></head><body><h1>Trace Explorer</h1><p>${escape(report.summary)}</p><p>Checked rules: ${escape(report.rules_checked.join(', '))}. Other rules are not included in this assessment.</p><table><thead><tr><th>Artifact</th><th>Title</th><th>Status</th><th>Links</th><th>Findings</th></tr></thead><tbody>${rows}</tbody></table></body></html>`;
  const options = Object.values(matrix).filter(n => n.file).map(n => ({ label: n.id, description: n.title, need: n }));
  // Artifact navigation uses the editor's validated picker; the webview executes no scripts.
  const selected = await vscode.window.showQuickPick(options, { placeHolder: 'Open a source artifact, or dismiss to explore the matrix' });
  if (selected?.need.file) {
    const root = fs.realpathSync(workspace);
    const target = fs.realpathSync(path.resolve(root,selected.need.file));
    if (!target.startsWith(root+path.sep)) throw new Error('Artifact path escapes workspace');
    await vscode.window.showTextDocument(vscode.Uri.file(target), { selection: new vscode.Range(Math.max(0,(selected.need.line??1)-1),0,Math.max(0,(selected.need.line??1)-1),0) });
  }
}
