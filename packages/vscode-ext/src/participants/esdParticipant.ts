/**
 * @esd chat participant — handles all ESD AI commands.
 *
 * Commands:
 *   /gates    — show gate pipeline status
 *   /swrq     — extract/list software requirements (SWE.1)
 *   /swa      — show/create architecture elements (SWE.2)
 *   /design   — show/create detailed design items (SWE.3)
 *   /code     — generate/fix C code, run G1+G2 (SWE.4)
 *   /review   — review changed code, run MISRA + clang-tidy (SWE.4)
 *   /unittest — generate/run unit tests, run G3+G4 (SWE.4)
 *   /itest    — integration tests + simulation (SWE.5)
 *   /qtest    — qualification test run G1-G7 (SWE.6)
 *   /trace    — traceability gap report (G7)
 */
import * as vscode from "vscode";
import {
  GATE_DEFINITIONS,
  AGENT_DEFINITIONS,
  type GateId,
} from "@esd-ai/core";
import { McpClientPool } from "../mcpClient";

const PARTICIPANT_ID = "esd-ai.esd";

type EsdCommand =
  | "swrq"
  | "swa"
  | "design"
  | "code"
  | "review"
  | "unittest"
  | "itest"
  | "qtest"
  | "trace"
  | "gates";

export class EsdChatParticipant {
  private pool: McpClientPool;

  constructor(private readonly context: vscode.ExtensionContext) {
    this.pool = new McpClientPool(context);
  }

  register(): void {
    const handler = vscode.chat.createChatParticipant(
      PARTICIPANT_ID,
      this.handleRequest.bind(this)
    );
    handler.iconPath = vscode.Uri.joinPath(
      this.context.extensionUri,
      "assets",
      "esd-ai-icon.png"
    );
    this.context.subscriptions.push(handler);
  }

  private workspace(): string {
    return vscode.workspace.workspaceFolders?.[0]?.uri.fsPath ?? "";
  }

  private async handleRequest(
    request: vscode.ChatRequest,
    _ctx: vscode.ChatContext,
    stream: vscode.ChatResponseStream,
    token: vscode.CancellationToken
  ): Promise<void> {
    const command = (request.command ?? "") as EsdCommand;
    const ws = this.workspace();

    try {
      switch (command) {
        case "gates":    await this.handleGates(stream); break;
        case "swrq":     await this.handleSwrq(request.prompt, stream); break;
        case "swa":      await this.handleSwa(request.prompt, stream); break;
        case "design":   await this.handleDesign(request.prompt, stream); break;
        case "code":     await this.handleCode(request.prompt, ws, stream, token); break;
        case "review":   await this.handleReview(request.prompt, ws, stream); break;
        case "unittest": await this.handleUnittest(request.prompt, ws, stream); break;
        case "itest":    await this.handleItest(request.prompt, ws, stream); break;
        case "qtest":    await this.handleQtest(ws, stream); break;
        case "trace":    await this.handleTrace(ws, stream); break;
        default:         await this.handleHelp(stream); break;
      }
    } catch (err) {
      stream.markdown(`\n\n> ⚠️ **Error:** ${String(err)}\n`);
    }
  }

  // ── /gates ────────────────────────────────────────────────────────────────

  private async handleGates(stream: vscode.ChatResponseStream): Promise<void> {
    stream.markdown("## ESD AI — Verification Gate Pipeline\n\n");
    const gateOrder: GateId[] = ["G1", "G2", "G3", "G4", "G5", "G6", "G7"];
    stream.markdown("| Gate | Name | Description | Active from | In IDE |\n");
    stream.markdown("|---|---|---|---|---|\n");
    for (const gateId of gateOrder) {
      const gate = GATE_DEFINITIONS[gateId];
      stream.markdown(
        `| **${gate.id}** | ${gate.displayName} | ${gate.description} | ${gate.activeFromMilestone} | ${gate.inIdeSubset ? "✅" : "CI only"} |\n`
      );
    }
    stream.markdown("\n---\n\n");
    stream.markdown("> Run `/trace` to check traceability, `/review` to run MISRA + clang-tidy.\n");
  }

  // ── /swrq ─────────────────────────────────────────────────────────────────

  private async handleSwrq(
    prompt: string,
    stream: vscode.ChatResponseStream
  ): Promise<void> {
    stream.markdown("## @esd /swrq — Software Requirements\n\n");
    const ws = this.workspace();
    const reqs = this.pool.get("esd_mcp_reqs");

    // List current requirements
    stream.markdown("**Parsing current needs graph…**\n\n");
    const graphJson = await reqs.callTool("parse_needs", { workspace: ws });
    const graph = JSON.parse(graphJson);
    const swrqs = graph.needs?.filter((n: { type: string }) => n.type === "SWRQ") ?? [];

    if (swrqs.length === 0) {
      stream.markdown("No `SWRQ_` requirements found. ");
      if (!prompt) {
        stream.markdown("Provide a description and I'll create a requirement, e.g.:\n\n");
        stream.markdown("> `@esd /swrq The system shall log sensor data at 100 Hz`\n");
        return;
      }
    } else {
      stream.markdown(`Found **${swrqs.length}** software requirements:\n\n`);
      for (const r of swrqs.slice(0, 20)) {
        stream.markdown(`- **${r.id}** — ${r.title} *(${r.status})*\n`);
      }
    }

    if (prompt) {
      stream.markdown("\n**Creating new requirement…**\n\n");
      const result = await reqs.callTool("create_need", {
        workspace: ws,
        need_type: "SWRQ",
        title: prompt.slice(0, 80),
        description: prompt,
        status: "proposed",
      });
      const data = JSON.parse(result);
      stream.markdown(`✅ Created **${data.id}** in \`${data.file}\`\n`);
    }
  }

  // ── /swa ──────────────────────────────────────────────────────────────────

  private async handleSwa(
    prompt: string,
    stream: vscode.ChatResponseStream
  ): Promise<void> {
    stream.markdown("## @esd /swa — Software Architecture\n\n");
    const ws = this.workspace();
    const reqs = this.pool.get("esd_mcp_reqs");

    const graphJson = await reqs.callTool("parse_needs", { workspace: ws });
    const graph = JSON.parse(graphJson);
    const swa = graph.needs?.filter((n: { type: string }) => n.type === "SWA") ?? [];

    if (swa.length === 0) {
      stream.markdown("No `SWA_` architecture elements found yet.\n\n");
      stream.markdown("The **Architect agent** (active from M2) will decompose approved `SWRQ_` items into components.\n");
    } else {
      stream.markdown(`Found **${swa.length}** architecture elements:\n\n`);
      for (const s of swa) {
        const satisfies = s.links?.satisfies?.join(", ") ?? "—";
        stream.markdown(`- **${s.id}** — ${s.title} *(satisfies: ${satisfies})*\n`);
      }
    }

    if (prompt) {
      const result = await reqs.callTool("create_need", {
        workspace: ws, need_type: "SWA", title: prompt.slice(0, 80),
        description: prompt, status: "proposed",
      });
      const data = JSON.parse(result);
      stream.markdown(`\n✅ Created **${data.id}**\n`);
    }
  }

  // ── /design ───────────────────────────────────────────────────────────────

  private async handleDesign(
    prompt: string,
    stream: vscode.ChatResponseStream
  ): Promise<void> {
    stream.markdown("## @esd /design — Detailed Design\n\n");
    const ws = this.workspace();
    const reqs = this.pool.get("esd_mcp_reqs");

    const graphJson = await reqs.callTool("parse_needs", { workspace: ws });
    const graph = JSON.parse(graphJson);
    const dd = graph.needs?.filter((n: { type: string }) => n.type === "DD") ?? [];

    if (dd.length === 0) {
      stream.markdown("No `DD_` design items found.\n\n");
      stream.markdown("The **Designer agent** (active from M3) elaborates `SWA_` elements into detailed C function contracts.\n");
    } else {
      stream.markdown(`Found **${dd.length}** design items:\n\n`);
      for (const d of dd) {
        const refines = d.links?.refines?.join(", ") ?? "—";
        stream.markdown(`- **${d.id}** — ${d.title} *(${d.status}, refines: ${refines})*\n`);
      }
    }

    if (prompt) {
      const docs = this.pool.get("esd_mcp_docs");
      const result = await docs.callTool("generate_design_doc", {
        workspace: ws, component: prompt.slice(0, 40),
      });
      const data = JSON.parse(result);
      stream.markdown(`\n✅ Design scaffold written to \`${data.rst_path}\`\n`);
    }
  }

  // ── /code ─────────────────────────────────────────────────────────────────

  private async handleCode(
    prompt: string,
    ws: string,
    stream: vscode.ChatResponseStream,
    token: vscode.CancellationToken
  ): Promise<void> {
    stream.markdown("## @esd /code — Build + MISRA Check (G1+G2)\n\n");
    if (!ws) { stream.markdown("> Open a workspace folder first.\n"); return; }

    // G1: Build
    stream.markdown("**G1: Building…**\n\n");
    const build = this.pool.get("esd_mcp_build");
    const buildJson = await build.callTool("configure", { workspace: ws, preset: "host-test" });
    const buildResult = JSON.parse(buildJson);
    const buildIcon = buildResult.status === "pass" ? "✅" : "❌";
    stream.markdown(`${buildIcon} **G1 Build:** ${buildResult.summary}\n\n`);

    if (buildResult.status !== "pass") {
      stream.markdown("```\n" + buildResult.details.slice(0, 1500) + "\n```\n");
      stream.markdown("\n> Fix build errors before proceeding.\n");
      return;
    }

    if (token.isCancellationRequested) return;

    // G2: MISRA
    stream.markdown("**G2: Running MISRA check…**\n\n");
    const analyze = this.pool.get("esd_mcp_analyze");
    const srcFiles = await this.collectCFiles(ws);
    if (srcFiles.length > 0) {
      const analysisJson = await analyze.callTool("misra_check", {
        files: srcFiles, workspace: ws,
      });
      const analysis = JSON.parse(analysisJson);
      const icon = analysis.status === "pass" ? "✅" : "⚠️";
      stream.markdown(`${icon} **G2 MISRA:** ${analysis.new_findings} findings\n\n`);
      if (analysis.findings?.length > 0) {
        for (const f of analysis.findings.slice(0, 10)) {
          stream.markdown(`- \`${f.file}:${f.line}\` — **${f.rule}** ${f.message}\n`);
        }
      }
    } else {
      stream.markdown("ℹ️ No C source files found in src/\n\n");
    }

    if (prompt) {
      stream.markdown(`\n> **Your request:** ${prompt}\n\n`);
      stream.markdown("Use the **Coder agent** (active from M1) to generate/fix C code. Currently in scaffolded mode.\n");
    }
  }

  // ── /review ───────────────────────────────────────────────────────────────

  private async handleReview(
    _prompt: string,
    ws: string,
    stream: vscode.ChatResponseStream
  ): Promise<void> {
    stream.markdown("## @esd /review — Static Analysis Review\n\n");
    if (!ws) { stream.markdown("> Open a workspace folder first.\n"); return; }

    const analyze = this.pool.get("esd_mcp_analyze");
    const srcFiles = await this.collectCFiles(ws);

    if (srcFiles.length === 0) {
      stream.markdown("No `.c` files found in `src/`.\n");
      return;
    }

    stream.markdown(`Analysing **${srcFiles.length}** C files…\n\n`);

    const [misraJson, clangJson] = await Promise.all([
      analyze.callTool("misra_check", { files: srcFiles, workspace: ws }),
      analyze.callTool("clang_tidy", { files: srcFiles, workspace: ws }),
    ]);

    const misra = JSON.parse(misraJson);
    const clang = JSON.parse(clangJson);

    const totalFindings = (misra.new_findings ?? 0) + (clang.new_findings ?? 0);
    const icon = totalFindings === 0 ? "✅" : "⚠️";
    stream.markdown(`${icon} **${totalFindings} total findings** (MISRA: ${misra.new_findings}, clang-tidy: ${clang.new_findings})\n\n`);

    if (misra.findings?.length > 0) {
      stream.markdown("### MISRA Findings\n\n");
      for (const f of misra.findings.slice(0, 15)) {
        stream.markdown(`- \`${f.file}:${f.line}\` — \`${f.rule}\` ${f.message}\n`);
      }
    }
    if (clang.findings?.length > 0) {
      stream.markdown("### clang-tidy Findings\n\n");
      for (const f of clang.findings.slice(0, 10)) {
        stream.markdown(`- \`${f.file}:${f.line}\` — ${f.message}\n`);
      }
    }
    if (misra.sarif_path) {
      stream.markdown(`\n📄 SARIF: \`${misra.sarif_path}\`\n`);
    }
  }

  // ── /unittest ─────────────────────────────────────────────────────────────

  private async handleUnittest(
    prompt: string,
    ws: string,
    stream: vscode.ChatResponseStream
  ): Promise<void> {
    stream.markdown("## @esd /unittest — Unit Tests + Coverage (G3+G4)\n\n");
    if (!ws) { stream.markdown("> Open a workspace folder first.\n"); return; }

    const test = this.pool.get("esd_mcp_test");
    const module = prompt || undefined;

    stream.markdown(`Running tests${module ? ` for module \`${module}\`` : ""}…\n\n`);
    const testJson = await test.callTool("run_unit_tests", {
      workspace: ws,
      ...(module ? { module } : {}),
      framework: "ceedling",
    });
    const testResult = JSON.parse(testJson);
    const testIcon = testResult.status === "pass" ? "✅" : "❌";
    stream.markdown(
      `${testIcon} **G3 Tests:** ${testResult.passed} passed, ${testResult.failed} failed, ${testResult.skipped} skipped\n\n`
    );

    if (testResult.failures?.length > 0) {
      stream.markdown("### Failures\n\n");
      for (const f of testResult.failures) {
        stream.markdown(`- **${f.test}** — ${f.message}\n`);
      }
    }

    // G4: Coverage
    const cov = this.pool.get("esd_mcp_coverage");
    stream.markdown("\n**G4: Running coverage…**\n\n");
    const covJson = await cov.callTool("report", { workspace: ws });
    const covResult = JSON.parse(covJson);
    const covIcon = covResult.status === "pass" ? "✅" : "⚠️";
    stream.markdown(
      `${covIcon} **G4 Coverage:** line=${covResult.line_pct}% (≥${covResult.line_threshold}%), ` +
        `branch=${covResult.branch_pct}% (≥${covResult.branch_threshold}%)\n`
    );
  }

  // ── /itest ────────────────────────────────────────────────────────────────

  private async handleItest(
    prompt: string,
    ws: string,
    stream: vscode.ChatResponseStream
  ): Promise<void> {
    stream.markdown("## @esd /itest — Integration Tests + Simulation (G6)\n\n");
    if (!ws) { stream.markdown("> Open a workspace folder first.\n"); return; }

    const sim = this.pool.get("esd_mcp_sim");

    // List available scenarios
    const scenariosJson = await sim.callTool("list_scenarios", { workspace: ws });
    const scenarios: Array<{ name: string; backend: string; swa_ids: string[] }> = JSON.parse(scenariosJson);

    if (scenarios.length === 0) {
      stream.markdown(
        "No simulation scenarios found in `tests/integration/scenarios/`.\n\n" +
          "Create `.resc` (Renode) or `.sh` (native) scenario scripts to run integration tests.\n"
      );
      return;
    }

    stream.markdown(`Found **${scenarios.length}** scenarios:\n\n`);
    for (const s of scenarios) {
      stream.markdown(`- **${s.name}** (${s.backend}) → verifies: ${s.swa_ids.join(", ") || "—"}\n`);
    }

    const targetScenario = prompt
      ? scenarios.find((s) => s.name.includes(prompt))
      : scenarios[0];
    if (!targetScenario) {
      stream.markdown(`\nNo scenario matches \`${prompt}\`.\n`);
      return;
    }

    stream.markdown(`\n**Running scenario: ${targetScenario.name}…**\n\n`);
    const simJson = await sim.callTool("run_simulation", {
      workspace: ws, scenario: (targetScenario as { name: string; path: string; backend: string; swa_ids: string[] }).path,
    });
    const simResult = JSON.parse(simJson);
    const icon = simResult.status === "pass" ? "✅" : "❌";
    stream.markdown(
      `${icon} **G6 Sim:** ${simResult.passed_assertions} passed, ${simResult.failed_assertions} failed\n`
    );
  }

  // ── /qtest ────────────────────────────────────────────────────────────────

  private async handleQtest(
    ws: string,
    stream: vscode.ChatResponseStream
  ): Promise<void> {
    stream.markdown("## @esd /qtest — Qualification Test Run (G1-G7)\n\n");
    if (!ws) { stream.markdown("> Open a workspace folder first.\n"); return; }

    stream.markdown("Running gate sequence…\n\n");

    const build = this.pool.get("esd_mcp_build");
    const analyze = this.pool.get("esd_mcp_analyze");
    const test = this.pool.get("esd_mcp_test");
    const cov = this.pool.get("esd_mcp_coverage");
    const trace = this.pool.get("esd_mcp_trace");

    const srcFiles = await this.collectCFiles(ws);
    const results: Record<string, { status: string; summary: string }> = {};

    const runGate = async (gid: string, fn: () => Promise<string>): Promise<boolean> => {
      const raw = await fn();
      const data = JSON.parse(raw);
      results[gid] = { status: data.status ?? "error", summary: data.summary ?? "" };
      const icon = data.status === "pass" ? "✅" : "❌";
      stream.markdown(`${icon} **${gid}:** ${data.summary ?? data.status}\n\n`);
      return data.status === "pass";
    };

    await runGate("G1", () => build.callTool("configure", { workspace: ws, preset: "host-test" }));
    if (srcFiles.length > 0) {
      await runGate("G2", () => analyze.callTool("misra_check", { files: srcFiles, workspace: ws }));
    }
    await runGate("G3", () => test.callTool("run_unit_tests", { workspace: ws, framework: "ceedling" }));
    await runGate("G4", () => cov.callTool("report", { workspace: ws }));
    await runGate("G7", () => trace.callTool("gap_report", { workspace: ws }));

    const allPass = Object.values(results).every((r) => r.status === "pass");
    stream.markdown(`\n---\n\n${allPass ? "✅ **QUALIFIED**" : "❌ **NOT QUALIFIED**"}\n`);
  }

  // ── /trace ────────────────────────────────────────────────────────────────

  private async handleTrace(
    ws: string,
    stream: vscode.ChatResponseStream
  ): Promise<void> {
    stream.markdown("## @esd /trace — Traceability Gap Report (G7)\n\n");
    if (!ws) { stream.markdown("> Open a workspace folder first.\n"); return; }

    const traceClient = this.pool.get("esd_mcp_trace");
    const gapJson = await traceClient.callTool("gap_report", { workspace: ws });
    const gap = JSON.parse(gapJson);
    const icon = gap.status === "pass" ? "✅" : "❌";
    stream.markdown(`${icon} **G7 Trace:** ${gap.violations?.length ?? 0} violations\n\n`);

    if (gap.violations?.length > 0) {
      stream.markdown("| Rule | Item | Message |\n|---|---|---|\n");
      for (const v of gap.violations) {
        stream.markdown(`| ${v.rule} | \`${v.item_id}\` | ${v.message} |\n`);
      }
    } else {
      stream.markdown("All trace rules R1–R7 satisfied. ✓\n");
    }

    // Also export the matrix
    const matrixJson = await traceClient.callTool("matrix_export", { workspace: ws });
    const matrix = JSON.parse(matrixJson);
    const count = Object.keys(matrix).length;
    stream.markdown(`\n📊 Traceability matrix: **${count} needs** loaded.\n`);
  }

  // ── /help ─────────────────────────────────────────────────────────────────

  private async handleHelp(stream: vscode.ChatResponseStream): Promise<void> {
    stream.markdown("## ESD AI\n\n");
    stream.markdown("AI assistant for embedded software across the ASPICE V-model (SWE.1–SWE.6).\n\n");
    stream.markdown("### Commands\n\n");
    stream.markdown("| Command | Phase | Description |\n|---|---|---|\n");
    const rows: Array<[string, string, string]> = [
      ["/gates",    "M0+", "Show verification gate pipeline"],
      ["/swrq",     "M1+", "List / create software requirements"],
      ["/swa",      "M2+", "List / create architecture elements"],
      ["/design",   "M3+", "List / scaffold detailed design items"],
      ["/code",     "M1+", "Build + MISRA check (G1+G2)"],
      ["/review",   "M1+", "Static analysis review (MISRA + clang-tidy)"],
      ["/unittest", "M1+", "Run unit tests + coverage (G3+G4)"],
      ["/itest",    "M5+", "Integration tests + simulation (G6)"],
      ["/qtest",    "M6+", "Full qualification run (G1-G7)"],
      ["/trace",    "M3+", "Traceability gap report (G7)"],
    ];
    for (const [cmd, ms, desc] of rows) {
      stream.markdown(`| \`${cmd}\` | ${ms} | ${desc} |\n`);
    }
    for (const [, agent] of Object.entries(AGENT_DEFINITIONS)) {
      void agent; // suppress unused
    }
  }

  // ── Helpers ───────────────────────────────────────────────────────────────

  private async collectCFiles(ws: string): Promise<string[]> {
    const uris = await vscode.workspace.findFiles(
      new vscode.RelativePattern(ws, "src/**/*.c"),
      "**/build/**"
    );
    return uris.map((u) => u.fsPath).slice(0, 50);
  }
}
