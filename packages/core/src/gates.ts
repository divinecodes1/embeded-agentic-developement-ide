/**
 * Gate model — definitions, thresholds, status aggregation.
 */

import type { GateId } from "./agents";

export type GateStatus = "pass" | "fail" | "error" | "skipped" | "pending";

export interface GateResult {
  gateId: GateId;
  status: GateStatus;
  summary: string;
  /** Path to the evidence file (SARIF, JUnit XML, JSON, etc.) */
  evidencePath?: string;
  /** Duration of the gate run in milliseconds */
  durationMs: number;
  /** Versions of tools used */
  toolVersions: Record<string, string>;
  /** For G2: number of new findings vs baseline */
  newFindings?: number;
  /** For G3: test counts */
  testsPassed?: number;
  testsFailed?: number;
  testsSkipped?: number;
  /** For G4: coverage percentages */
  lineCoverage?: number;
  branchCoverage?: number;
  mcdcCoverage?: number;
  /** For G7: trace violations */
  traceViolations?: TraceViolation[];
}

export interface TraceViolation {
  rule: "R1" | "R2" | "R3" | "R4" | "R5" | "R6" | "R7";
  itemId: string;
  message: string;
}

export interface CoverageThresholds {
  lineMin: number;   // default: 90
  branchMin: number; // default: 80
  mcdcRequired: boolean; // default: true (from M4)
}

export const DEFAULT_COVERAGE_THRESHOLDS: CoverageThresholds = {
  lineMin: 90,
  branchMin: 80,
  mcdcRequired: false, // enabled from M4
};

export interface GateDefinition {
  id: GateId;
  displayName: string;
  description: string;
  /** Milestone from which this gate is active */
  activeFromMilestone: "M0" | "M1" | "M2" | "M3" | "M4" | "M5";
  /** Whether this gate runs in the IDE fast subset */
  inIdeSubset: boolean;
}

export const GATE_DEFINITIONS: Record<GateId, GateDefinition> = {
  G1: {
    id: "G1",
    displayName: "Build",
    description: "Compiles for host + target, zero warnings (-Wall -Wextra)",
    activeFromMilestone: "M1",
    inIdeSubset: true,
  },
  G2: {
    id: "G2",
    displayName: "Static Analysis",
    description: "clang-tidy + cppcheck MISRA: no new findings vs baseline",
    activeFromMilestone: "M1",
    inIdeSubset: true,
  },
  G3: {
    id: "G3",
    displayName: "Unit Tests",
    description: "All unit tests pass",
    activeFromMilestone: "M1",
    inIdeSubset: true,
  },
  G4: {
    id: "G4",
    displayName: "Coverage",
    description: "Statement ≥ 90%, branch ≥ 80%, MC/DC reported",
    activeFromMilestone: "M1",
    inIdeSubset: true,
  },
  G5: {
    id: "G5",
    displayName: "Design Consistency",
    description: "Design ↔ code consistency; contract checks (Frama-C/CBMC)",
    activeFromMilestone: "M3",
    inIdeSubset: false,
  },
  G6: {
    id: "G6",
    displayName: "Simulation Tests",
    description: "Integration + qualification tests in Renode/QEMU",
    activeFromMilestone: "M4",
    inIdeSubset: false,
  },
  G7: {
    id: "G7",
    displayName: "Trace Completeness",
    description: "Trace rules R1–R7 satisfied for changed items",
    activeFromMilestone: "M3",
    inIdeSubset: false,
  },
};

/** Aggregate multiple gate results into an overall status. */
export function aggregateGates(results: GateResult[]): GateStatus {
  if (results.length === 0) return "pending";
  if (results.some((r) => r.status === "fail" || r.status === "error")) {
    return "fail";
  }
  if (results.every((r) => r.status === "pass")) {
    return "pass";
  }
  if (results.some((r) => r.status === "pending")) {
    return "pending";
  }
  return "skipped";
}
