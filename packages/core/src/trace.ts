/**
 * Trace model — need types, link rules, validation.
 * Corresponds to section 7 of the design plan.
 */

export type NeedType = "SHUC" | "SWRQ" | "SWA" | "DD" | "UT" | "IT" | "QT";

export type NeedStatus = "draft" | "review" | "approved";
export type NeedAuthor = "human" | "agent";

export interface NeedItem {
  id: string;         // e.g. "SWRQ_001"
  type: NeedType;
  title: string;
  status: NeedStatus;
  author: NeedAuthor;
  /** Set when author === "agent" */
  generatedBy?: {
    model: string;
    modelVersion: string;
    promptId: string;
  };
  reviewer?: string;
  version: string;
  /** Links to other need IDs */
  links: NeedLink[];
}

export type LinkType =
  | "derives_from"   // SWRQ -> SHUC
  | "satisfies"      // SWA  -> SWRQ
  | "refines"        // DD   -> SWA
  | "verifies"       // UT/IT/QT -> DD/SWA/SWRQ
  | "implements";    // CODE tag -> DD

export interface NeedLink {
  type: LinkType;
  targetId: string;
}

/** Trace rules R1–R7 */
export type TraceRuleId = "R1" | "R2" | "R3" | "R4" | "R5" | "R6" | "R7";

export const TRACE_RULE_DESCRIPTIONS: Record<TraceRuleId, string> = {
  R1: "Every SWRQ is linked to at least one SHUC",
  R2: "Every SWRQ is satisfied by at least one SWA element",
  R3: "Every SWA element is refined by at least one DD",
  R4: "Every DD is implemented by code and verified by at least one UT",
  R5: "Every SWA interface is verified by at least one IT",
  R6: "Every SWRQ is verified by at least one QT with a passing result",
  R7: "No orphan code units (untagged production code)",
};

/** ID prefix for each need type */
export const NEED_ID_PREFIX: Record<NeedType, string> = {
  SHUC: "SHUC_",
  SWRQ: "SWRQ_",
  SWA: "SWA_",
  DD: "DD_",
  UT: "UT_",
  IT: "IT_",
  QT: "QT_",
};

/** Expected link type for each trace rule */
export const ALLOWED_LINK_TYPES_BY_NEED: Record<NeedType, LinkType[]> = {
  SHUC: [],
  SWRQ: ["derives_from"],
  SWA: ["satisfies"],
  DD: ["refines"],
  UT: ["verifies"],
  IT: ["verifies"],
  QT: ["verifies"],
};
