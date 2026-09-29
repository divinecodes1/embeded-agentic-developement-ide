/** Trusted editor adapter for the shared MCP stdio transport. */
import * as fs from "node:fs";
import * as path from "node:path";
import * as vscode from "vscode";
import { StdioTransport } from "./transport";
const SERVERS = new Set(["esd_mcp_build", "esd_mcp_analyze", "esd_mcp_test", "esd_mcp_coverage",
  "esd_mcp_trace", "esd_mcp_reqs", "esd_mcp_docs", "esd_mcp_sim", "esd_mcp_hil", "esd_mcp_pipeline"]);

export class McpClient {
  private transport: StdioTransport | undefined;
  constructor(private readonly serverModule: string, private readonly workspaceRoot: string,
              private readonly extensionRoot = "") {
    if (!SERVERS.has(serverModule)) throw new Error("Unknown ESD MCP server");
  }
  async start(): Promise<void> {
    if (!vscode.workspace.isTrusted) throw new Error("Trust this workspace before executing ESD tools");
    if (!this.workspaceRoot) throw new Error("Open a workspace before executing ESD tools");
    if (!this.transport) {
      const config = vscode.workspace.getConfiguration("esd-ai");
      const roots = [config.get<string>("mcpServersPath") ?? "", path.join(this.workspaceRoot, "mcp-servers"),
                    path.resolve(this.extensionRoot, "..", "..", "mcp-servers"), path.join(this.extensionRoot, "mcp-servers")].filter(Boolean);
      const serverRoot = roots.find((p) => fs.existsSync(path.join(p, this.serverModule)));
      const pythonPaths = serverRoot ? fs.readdirSync(serverRoot).filter((name) => name.startsWith("esd_mcp_")).map((name) => path.join(serverRoot, name)) : [];
      const bundled = path.join(this.extensionRoot, "python");
      if (fs.existsSync(bundled)) pythonPaths.push(bundled);
      if (process.env.PYTHONPATH) pythonPaths.push(process.env.PYTHONPATH);
      this.transport = new StdioTransport({
        command: config.get<string>("pythonPath") || "python",
        args: ["-B", "-m", this.serverModule+".server"], cwd: this.workspaceRoot,
        env: { ...process.env, PYTHONPATH: pythonPaths.join(path.delimiter), PYTHONIOENCODING: "utf-8",
               ESD_WORKSPACE_ROOT: this.workspaceRoot },
      });
    }
    await this.transport.start();
  }
  async callTool(name: string, args: Record<string, unknown>, signal?: AbortSignal): Promise<string> {
    await this.start();
    const response = await this.transport!.call("tools/call", { name, arguments: args }, signal) as {
      isError?: boolean; content?: Array<{ type: string; text?: string }>;
    };
    const text = response.content?.filter(c => c.type === "text").map(c => c.text ?? "").join("\n") ?? "";
    if (response.isError) throw new Error(text || "MCP tool failed");
    if (!text) throw new Error("MCP returned no structured result");
    JSON.parse(text);
    return text;
  }
  async listTools(): Promise<Array<{ name: string; description: string }>> {
    await this.start();
    const response = await this.transport!.call("tools/list", {}) as { tools?: Array<{ name: string; description: string }> };
    return response.tools ?? [];
  }
  dispose(): void { this.transport?.dispose(); this.transport = undefined; }
}
export class McpClientPool {
  private readonly clients = new Map<string, McpClient>();
  constructor(private readonly context: vscode.ExtensionContext) {
    context.subscriptions.push({ dispose: () => this.disposeAll() });
  }
  get(serverModule: string, workspaceRoot?: string): McpClient {
    const ws = workspaceRoot ?? vscode.workspace.workspaceFolders?.[0]?.uri.fsPath ?? "";
    const key = ws+"|"+serverModule;
    if (!this.clients.has(key)) this.clients.set(key, new McpClient(serverModule, ws, this.context.extensionPath));
    return this.clients.get(key)!;
  }
  disposeAll(): void { for (const client of this.clients.values()) client.dispose(); this.clients.clear(); }
}
