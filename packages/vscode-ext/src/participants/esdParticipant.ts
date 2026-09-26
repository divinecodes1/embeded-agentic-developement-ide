/**
 * @esd chat participant — handles all /swrq /swa /design /code /review
 * /unittest /itest /qtest /trace /gates commands.
 *
 * In M0 (Sprint 1) this participant is scaffolded: /gates lists the gate
 * pipeline and all other commands acknowledge the request and explain which
 * milestone they become functional.
 *
 * Real agent logic (MCP tool calls, gate runs, provenance) arrives in M1.
 */
import * as vscode from "vscode";
import {
  GATE_DEFINITIONS,
  AGENT_DEFINITIONS,
  type GateId,
} from "@esd-ai/core";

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

/** Milestone when each command becomes functional */
const COMMAND_MILESTONE: Record<EsdCommand, string> = {
  swrq: "M3",
  swa: "M3",
  design: "M3",
  code: "M1",
  review: "M1",
  unittest: "M1",
  itest: "M4",
  qtest: "M4",
  trace: "M3",
  gates: "M0",
};

export class EsdChatParticipant {
  constructor(private readonly context: vscode.ExtensionContext) {}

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

  private async handleRequest(
    request: vscode.ChatRequest,
    _context: vscode.ChatContext,
    stream: vscode.ChatResponseStream,
    _token: vscode.CancellationToken
  ): Promise<void> {
    const command = (request.command ?? "") as EsdCommand;

    switch (command) {
      case "gates":
        await this.handleGates(stream);
        break;
      default:
        await this.handlePlaceholder(command || "help", request.prompt, stream);
        break;
    }
  }

  /** /gates — show the full gate pipeline with current status */
  private async handleGates(
    stream: vscode.ChatResponseStream
  ): Promise<void> {
    stream.markdown("## ESD AI — Verification Gate Pipeline\n\n");
    stream.markdown(
      "Each change proposed by an agent passes through the following gates " +
        "before reaching human review.\n\n"
    );

    const gateOrder: GateId[] = ["G1", "G2", "G3", "G4", "G5", "G6", "G7"];

    stream.markdown("| Gate | Name | Description | Active from | In IDE? |\n");
    stream.markdown("|---|---|---|---|---|\n");

    for (const gateId of gateOrder) {
      const gate = GATE_DEFINITIONS[gateId];
      const ideIcon = gate.inIdeSubset ? "✅" : "CI only";
      stream.markdown(
        `| **${gate.id}** | ${gate.displayName} | ${gate.description} | ${gate.activeFromMilestone} | ${ideIcon} |\n`
      );
    }

    stream.markdown("\n---\n\n");
    stream.markdown("### Current Milestone: M0 — Foundation\n\n");
    stream.markdown(
      "Gates **G1–G4** become active in **M1** (November 2026). " +
        "The Gate Dashboard UI arrives in M1 as well.\n\n"
    );
    stream.markdown(
      "> **Tip:** Use `/code`, `/review`, or `/unittest` to invoke the coding " +
        "agents once M1 is complete.\n"
    );
  }

  /** Placeholder response for commands not yet implemented */
  private async handlePlaceholder(
    command: string,
    prompt: string,
    stream: vscode.ChatResponseStream
  ): Promise<void> {
    const knownCommands: EsdCommand[] = [
      "swrq", "swa", "design", "code", "review",
      "unittest", "itest", "qtest", "trace",
    ];

    if (!knownCommands.includes(command as EsdCommand)) {
      stream.markdown("## ESD AI\n\n");
      stream.markdown(
        "I'm **ESD AI** — an AI assistant for embedded software development " +
          "across the ASPICE V-model (SWE.1–SWE.6).\n\n"
      );
      stream.markdown("### Available commands\n\n");
      for (const [id, agent] of Object.entries(AGENT_DEFINITIONS)) {
        const milestone = COMMAND_MILESTONE[agent.command.slice(1) as EsdCommand];
        const status = milestone === "M0" ? "✅ active" : `🔜 active in ${milestone}`;
        stream.markdown(`- \`${agent.command}\` — **${agent.displayName}** (${agent.phase}) — ${status}\n`);
      }
      stream.markdown("\n- `/gates` — Show the gate pipeline status ✅ active\n");
      return;
    }

    const milestone = COMMAND_MILESTONE[command as EsdCommand];
    const agentEntry = Object.values(AGENT_DEFINITIONS).find(
      (a) => a.command === `/${command}`
    );

    stream.markdown(`## @esd /${command}\n\n`);

    if (prompt) {
      stream.markdown(`**Your request:** ${prompt}\n\n`);
    }

    stream.markdown(
      `The **${agentEntry?.displayName ?? command}** agent (${agentEntry?.phase ?? "?"}) ` +
        `becomes functional in milestone **${milestone}**.\n\n`
    );

    stream.markdown("**What this agent will do:**\n\n");

    const descriptions: Partial<Record<EsdCommand, string>> = {
      swrq:
        "Extract software requirements from hardware specs, datasheets and notes. " +
        "Create typed SWRQ_ needs items in sphinx-needs format, linked to SHUC_ " +
        "stakeholder use cases. Gate: schema valid, quality lint, upward links.",
      swa:
        "Propose a software architecture allocating all SWRQ_ requirements to SWA_ " +
        "architecture elements. Gate: every SWRQ allocated, interfaces consistent.",
      design:
        "Generate detailed design (DD_) elements refining the architecture. " +
        "Includes interface contracts that Frama-C/CBMC can check. Gate: design↔code match.",
      code:
        "Generate or fix C source code against detailed design items. Runs G1 (build) " +
        "and G2 (MISRA analysis) in a loop until gates pass. Max 5 retries.",
      review:
        "Review changed C code against the coding guidelines skill, run G1+G2, " +
        "report findings as SARIF in the Problems panel.",
      unittest:
        "Generate Ceedling/GoogleTest unit tests for selected design items. " +
        "Runs G3 (tests pass) and G4 (≥90% stmt, ≥80% branch, MC/DC) in a loop.",
      itest:
        "Generate integration test scenarios for SWA_ interface elements, " +
        "executed in Renode/QEMU simulation (G6).",
      qtest:
        "Generate qualification tests ensuring every SWRQ_ has a passing test result (G6+G7).",
      trace:
        "Parse needs.json and report trace violations (rules R1–R7). " +
        "Show the traceability matrix for changed items.",
    };

    if (descriptions[command as EsdCommand]) {
      stream.markdown(descriptions[command as EsdCommand]!);
      stream.markdown("\n\n");
    }

    stream.markdown(
      `> **Status:** Scaffolded in M0. Full implementation starts in ${milestone}.\n`
    );
  }
}
