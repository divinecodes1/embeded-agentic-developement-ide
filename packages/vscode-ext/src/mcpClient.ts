/**
 * McpClient — thin stdio JSON-RPC client for ESD AI MCP servers.
 *
 * Spawns a Python MCP server as a child process and sends tool/call
 * requests over stdin/stdout using the MCP JSON-RPC protocol.
 */
import * as cp from "child_process";
import * as path from "path";
import * as vscode from "vscode";

interface JsonRpcRequest {
  jsonrpc: "2.0";
  id: number;
  method: string;
  params: unknown;
}

interface JsonRpcResponse {
  jsonrpc: "2.0";
  id: number;
  result?: unknown;
  error?: { code: number; message: string };
}

interface McpToolResult {
  content: Array<{ type: string; text: string }>;
  isError?: boolean;
}

export class McpClient {
  private proc: cp.ChildProcess | null = null;
  private pending = new Map<number, { resolve: (v: unknown) => void; reject: (e: Error) => void }>();
  private nextId = 1;
  private buf = "";
  private initialized = false;

  constructor(
    private readonly serverModule: string,
    _workspaceRoot: string
  ) { void _workspaceRoot; }

  private get pythonPath(): string {
    const config = vscode.workspace.getConfiguration("esd-ai");
    return config.get<string>("pythonPath") ?? "python";
  }

  private get serverPackageDir(): string {
    // mcp-servers/<serverModule>/ relative to extension root
    const extRoot = path.dirname(path.dirname(__dirname));
    return path.join(extRoot, "mcp-servers", this.serverModule);
  }

  async start(): Promise<void> {
    if (this.proc) return;

    this.proc = cp.spawn(
      this.pythonPath,
      ["-m", `${this.serverModule}.server`],
      {
        cwd: this.serverPackageDir,
        env: { ...process.env, PYTHONPATH: this.serverPackageDir },
        stdio: ["pipe", "pipe", "pipe"],
      }
    );

    this.proc.stdout?.on("data", (chunk: Buffer) => {
      this.buf += chunk.toString();
      this.drainBuffer();
    });

    this.proc.stderr?.on("data", (chunk: Buffer) => {
      // MCP servers log to stderr; ignore in production
      void chunk;
    });

    this.proc.on("exit", () => {
      this.proc = null;
      this.initialized = false;
    });

    // MCP handshake: initialize
    await this.send("initialize", {
      protocolVersion: "2024-11-05",
      capabilities: {},
      clientInfo: { name: "esd-ai-vscode", version: "0.1.0" },
    });
    await this.send("notifications/initialized", {});
    this.initialized = true;
  }

  async callTool(name: string, args: Record<string, unknown>): Promise<string> {
    if (!this.initialized) await this.start();
    const response = await this.send("tools/call", { name, arguments: args }) as McpToolResult;
    if (response.isError) {
      const text = response.content?.[0]?.text ?? "unknown error";
      throw new Error(`MCP tool '${name}' returned error: ${text}`);
    }
    return response.content?.[0]?.text ?? "{}";
  }

  async listTools(): Promise<Array<{ name: string; description: string }>> {
    if (!this.initialized) await this.start();
    const response = await this.send("tools/list", {}) as { tools: Array<{ name: string; description: string }> };
    return response.tools ?? [];
  }

  private async send(method: string, params: unknown): Promise<unknown> {
    if (!this.proc?.stdin) throw new Error(`${this.serverModule} process not running`);
    const id = this.nextId++;
    const request: JsonRpcRequest = { jsonrpc: "2.0", id, method, params };
    return new Promise((resolve, reject) => {
      this.pending.set(id, { resolve, reject });
      this.proc!.stdin!.write(JSON.stringify(request) + "\n");
    });
  }

  private drainBuffer(): void {
    const lines = this.buf.split("\n");
    this.buf = lines.pop() ?? "";
    for (const line of lines) {
      if (!line.trim()) continue;
      try {
        const msg = JSON.parse(line) as JsonRpcResponse;
        const pending = this.pending.get(msg.id);
        if (!pending) continue;
        this.pending.delete(msg.id);
        if (msg.error) {
          pending.reject(new Error(msg.error.message));
        } else {
          pending.resolve(msg.result);
        }
      } catch {
        // ignore non-JSON lines
      }
    }
  }

  dispose(): void {
    this.proc?.kill();
    this.proc = null;
    this.initialized = false;
    for (const { reject } of this.pending.values()) {
      reject(new Error("McpClient disposed"));
    }
    this.pending.clear();
  }
}

/** Pool of MCP clients keyed by server module name */
export class McpClientPool {
  private clients = new Map<string, McpClient>();
  private workspaceRoot: string;

  constructor(context: vscode.ExtensionContext) {
    this.workspaceRoot = vscode.workspace.workspaceFolders?.[0]?.uri.fsPath ?? "";
    context.subscriptions.push({ dispose: () => this.disposeAll() });
  }

  get(serverModule: string): McpClient {
    if (!this.clients.has(serverModule)) {
      this.clients.set(serverModule, new McpClient(serverModule, this.workspaceRoot));
    }
    return this.clients.get(serverModule)!;
  }

  disposeAll(): void {
    for (const client of this.clients.values()) client.dispose();
    this.clients.clear();
  }
}
