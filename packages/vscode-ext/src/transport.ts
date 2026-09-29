/** Bounded MCP stdio transport, independent of the editor host. */
import { spawn, type ChildProcessWithoutNullStreams } from "node:child_process";
import { StringDecoder } from "node:string_decoder";

interface Pending {
  resolve(value: unknown): void;
  reject(error: Error): void;
  timer: ReturnType<typeof setTimeout>;
  cleanup(): void;
}

export interface TransportOptions {
  command: string;
  args: string[];
  cwd: string;
  env?: NodeJS.ProcessEnv;
  timeoutMs?: number;
}

export class StdioTransport {
  private process: ChildProcessWithoutNullStreams | undefined;
  private startup: Promise<void> | undefined;
  private readonly pending = new Map<number, Pending>();
  private nextId = 1;
  private buffer = "";
  private decoder = new StringDecoder("utf8");
  private stderr = "";
  private disposed = false;

  constructor(private readonly options: TransportOptions) {}

  start(): Promise<void> {
    if (this.disposed) return Promise.reject(new Error("MCP transport is disposed"));
    if (this.startup) return this.startup;
    this.startup = this.initialize().catch((error: unknown) => {
      this.fail(error instanceof Error ? error : new Error(String(error)));
      throw error;
    });
    return this.startup;
  }

  private async initialize(): Promise<void> {
    this.buffer = "";
    this.stderr = "";
    this.decoder = new StringDecoder("utf8");
    const child = spawn(this.options.command, this.options.args, {
      cwd: this.options.cwd, env: this.options.env, stdio: "pipe", shell: false, windowsHide: true,
    });
    this.process = child;
    child.stdout.on("data", (chunk: Buffer) => this.consume(this.decoder.write(chunk)));
    child.stderr.on("data", (chunk: Buffer) => { this.stderr = (this.stderr + chunk.toString()).slice(-8192); });
    child.stdin.on("error", (error) => this.fail(error));
    child.on("error", (error) => this.fail(error));
    child.on("exit", (code, signal) => {
      if (this.process === child) this.fail(new Error(`MCP server exited (${code ?? signal}). ${this.stderr}`));
    });
    await this.request("initialize", {
      protocolVersion: "2024-11-05", capabilities: {},
      clientInfo: { name: "esd-ai", version: "0.1.0" },
    }, undefined, 15000);
    // Notifications have no ID and do not receive a response.
    this.notify("notifications/initialized", {});
  }

  async call(method: string, params: unknown, signal?: AbortSignal): Promise<unknown> {
    await this.start();
    return this.request(method, params, signal);
  }

  private notify(method: string, params: unknown): void {
    if (!this.process?.stdin.writable) throw new Error("MCP server is not writable");
    this.process.stdin.write(JSON.stringify({ jsonrpc: "2.0", method, params }) + "\n");
  }

  private request(method: string, params: unknown, signal?: AbortSignal, timeout?: number): Promise<unknown> {
    if (signal?.aborted) return Promise.reject(new Error("MCP request cancelled"));
    if (!this.process?.stdin.writable) return Promise.reject(new Error("MCP server is not running"));
    const id = this.nextId++;
    return new Promise((resolve, reject) => {
      const cancel = (): void => {
        try { this.notify("notifications/cancelled", { requestId: id, reason: "User cancellation" }); } catch { /* process ended */ }
        // Deterministic tools can block their event loop; terminate the owned process too.
        this.fail(new Error("MCP request cancelled"));
      };
      const timer = setTimeout(() => this.fail(new Error(`MCP request timed out: ${method}`)), timeout ?? this.options.timeoutMs ?? 330000);
      signal?.addEventListener("abort", cancel, { once: true });
      this.pending.set(id, { resolve, reject, timer, cleanup: () => signal?.removeEventListener("abort", cancel) });
      this.process!.stdin.write(JSON.stringify({ jsonrpc: "2.0", id, method, params }) + "\n", (error) => {
        if (error) this.fail(error);
      });
    });
  }

  private consume(chunk: string): void {
    this.buffer += chunk;
    if (Buffer.byteLength(this.buffer, "utf8") > 16 * 1024 * 1024) {
      this.fail(new Error("MCP response exceeds the 16 MiB limit"));
      return;
    }
    for (;;) {
      const end = this.buffer.indexOf("\n");
      if (end < 0) return;
      const line = this.buffer.slice(0, end);
      this.buffer = this.buffer.slice(end + 1);
      if (!line.trim()) continue;
      try {
        const message = JSON.parse(line) as { jsonrpc?: string; id?: number; method?: string; result?: unknown; error?: { message?: string } };
        if (message.jsonrpc !== "2.0") throw new Error("Invalid JSON-RPC version");
        if (message.id === undefined || message.method) continue;
        const pending = this.pending.get(message.id);
        if (!pending) continue;
        this.pending.delete(message.id);
        clearTimeout(pending.timer);
        pending.cleanup();
        if (message.error) pending.reject(new Error(message.error.message ?? "MCP request failed"));
        else pending.resolve(message.result);
      } catch (error) {
        this.fail(new Error(`Invalid MCP output: ${String(error)}`));
        return;
      }
    }
  }

  private fail(error: Error): void {
    const child = this.process;
    this.process = undefined;
    this.startup = undefined;
    child?.kill();
    for (const pending of this.pending.values()) {
      clearTimeout(pending.timer);
      pending.cleanup();
      pending.reject(error);
    }
    this.pending.clear();
  }

  dispose(): void {
    this.disposed = true;
    this.fail(new Error("MCP transport disposed"));
  }
}
