/**
 * Agent definitions — roles, tool allow-lists, phase mappings.
 * No dependency on VS Code or Theia APIs.
 */

export type AgentId =
  | "req-extractor"
  | "architect"
  | "designer"
  | "coder"
  | "reviewer"
  | "unit-tester"
  | "integrator"
  | "qualifier"
  | "trace-auditor";

export type VModelPhase =
  | "SWE.1"
  | "SWE.2"
  | "SWE.3"
  | "SWE.4"
  | "SWE.5"
  | "SWE.6"
  | "cross";

/** MCP tool identifier: "<server>:<tool_name>" */
export type McpToolRef = string;

export interface AgentDefinition {
  id: AgentId;
  /** Human-readable name shown in the UI */
  displayName: string;
  phase: VModelPhase;
  /** Chat participant slash command, e.g. "/swrq" */
  command: string;
  /** Explicit allow-list of MCP tools this agent may call */
  allowedTools: McpToolRef[];
  /** Gates that must pass before the agent declares success */
  requiredGates: GateId[];
  /** Max gate-repair iterations before escalating to human */
  maxRetries: number;
}

export const AGENT_DEFINITIONS: Record<AgentId, AgentDefinition> = {
  "req-extractor": {
    id: "req-extractor",
    displayName: "Requirement Extractor",
    phase: "SWE.1",
    command: "/swrq",
    allowedTools: [
      "esd-mcp-reqs:parse_needs",
      "esd-mcp-reqs:create_need",
      "esd-mcp-reqs:link_needs",
      "esd-mcp-reqs:validate_needs",
      "esd-mcp-trace:gap_report",
      "esd-mcp-docs:build_docs",
    ],
    requiredGates: ["G7"],
    maxRetries: 5,
  },
  architect: {
    id: "architect",
    displayName: "Architect",
    phase: "SWE.2",
    command: "/swa",
    allowedTools: [
      "esd-mcp-reqs:parse_needs",
      "esd-mcp-reqs:create_need",
      "esd-mcp-reqs:link_needs",
      "esd-mcp-reqs:validate_needs",
      "esd-mcp-trace:gap_report",
    ],
    requiredGates: ["G7"],
    maxRetries: 5,
  },
  designer: {
    id: "designer",
    displayName: "Designer",
    phase: "SWE.3",
    command: "/design",
    allowedTools: [
      "esd-mcp-reqs:parse_needs",
      "esd-mcp-reqs:create_need",
      "esd-mcp-reqs:link_needs",
      "esd-mcp-reqs:validate_needs",
      "esd-mcp-docs:generate_design_doc",
      "esd-mcp-analyze:misra_check",
    ],
    requiredGates: ["G5", "G7"],
    maxRetries: 5,
  },
  coder: {
    id: "coder",
    displayName: "Coder",
    phase: "SWE.4",
    command: "/code",
    allowedTools: [
      "esd-mcp-build:configure",
      "esd-mcp-build:build",
      "esd-mcp-analyze:misra_check",
      "esd-mcp-analyze:clang_tidy",
    ],
    requiredGates: ["G1", "G2"],
    maxRetries: 5,
  },
  reviewer: {
    id: "reviewer",
    displayName: "Reviewer",
    phase: "SWE.4",
    command: "/review",
    allowedTools: [
      "esd-mcp-build:build",
      "esd-mcp-analyze:misra_check",
      "esd-mcp-analyze:clang_tidy",
    ],
    requiredGates: ["G1", "G2"],
    maxRetries: 5,
  },
  "unit-tester": {
    id: "unit-tester",
    displayName: "Unit Tester",
    phase: "SWE.4",
    command: "/unittest",
    allowedTools: [
      "esd-mcp-test:run_unit_tests",
      "esd-mcp-coverage:report",
    ],
    requiredGates: ["G3", "G4"],
    maxRetries: 5,
  },
  integrator: {
    id: "integrator",
    displayName: "Integrator",
    phase: "SWE.5",
    command: "/itest",
    allowedTools: [
      "esd-mcp-build:build",
      "esd-mcp-sim:list_scenarios",
      "esd-mcp-sim:run_simulation",
      "esd-mcp-sim:check_sim_coverage",
      "esd-mcp-trace:gap_report",
    ],
    requiredGates: ["G1", "G6"],
    maxRetries: 5,
  },
  qualifier: {
    id: "qualifier",
    displayName: "Qualifier",
    phase: "SWE.6",
    command: "/qtest",
    allowedTools: [
      "esd-mcp-build:build",
      "esd-mcp-test:run_unit_tests",
      "esd-mcp-sim:run_simulation",
      "esd-mcp-hil:flash_and_test",
      "esd-mcp-hil:get_hil_report",
      "esd-mcp-hil:list_targets",
      "esd-mcp-trace:gap_report",
    ],
    requiredGates: ["G6", "G7"],
    maxRetries: 5,
  },
  "trace-auditor": {
    id: "trace-auditor",
    displayName: "Trace Auditor",
    phase: "cross",
    command: "/trace",
    allowedTools: [
      "esd-mcp-trace:gap_report",
      "esd-mcp-trace:matrix_export",
    ],
    requiredGates: ["G7"],
    maxRetries: 3,
  },
};

/** All available gate IDs */
export type GateId = "G1" | "G2" | "G3" | "G4" | "G5" | "G6" | "G7";
