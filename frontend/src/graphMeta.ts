/** Shared vocabulary for System Intent graph layout, styling, and legend. */

export const TYPE_COLORS: Record<string, string> = {
  Goal: "var(--goal)",
  Requirement: "var(--requirement)",
  Constraint: "var(--constraint)",
  Assumption: "var(--assumption)",
  DesignDecision: "var(--decision)",
  SystemElement: "var(--element)",
  Evidence: "var(--evidence)",
  Verification: "var(--verification)",
};

/** Left-to-right engineering layers. */
export const TYPE_COLUMNS: Record<string, number> = {
  Goal: 0,
  Requirement: 1,
  Constraint: 1,
  Assumption: 1,
  DesignDecision: 2,
  SystemElement: 3,
  Evidence: 4,
  Verification: 4,
};

/** Vertical sort within a mixed column (lower = higher on screen). */
export const TYPE_ROW_ORDER: Record<string, number> = {
  Goal: 0,
  Requirement: 0,
  Constraint: 1,
  Assumption: 2,
  DesignDecision: 0,
  SystemElement: 0,
  Evidence: 0,
  Verification: 1,
};

export const LANE_HEADERS: {
  column: number;
  label: string;
  subtitle: string;
  shortSubtitle: string;
}[] = [
  { column: 0, label: "Goals", subtitle: "Why the system exists", shortSubtitle: "Why" },
  {
    column: 1,
    label: "Intent",
    subtitle: "Requirements · Constraints · Assumptions",
    shortSubtitle: "Req · Con · Asm",
  },
  { column: 2, label: "Design", subtitle: "Choices", shortSubtitle: "Choices" },
  { column: 3, label: "System", subtitle: "Realization", shortSubtitle: "Build" },
  {
    column: 4,
    label: "Proof",
    subtitle: "Evidence · Verification",
    shortSubtitle: "Evidence",
  },
];

/** Entity types that belong to each lane column. */
export const LANE_TYPES: Record<number, string[]> = {
  0: ["Goal"],
  1: ["Requirement", "Constraint", "Assumption"],
  2: ["DesignDecision"],
  3: ["SystemElement"],
  4: ["Evidence", "Verification"],
};

export function laneForEntityType(entityType: string): number {
  return TYPE_COLUMNS[entityType] ?? 2;
}

export const TYPE_MEANINGS: { type: string; meaning: string }[] = [
  { type: "Goal", meaning: "Top-level outcome the system is meant to achieve." },
  {
    type: "Requirement",
    meaning: "A measurable capability or quality the system must satisfy.",
  },
  {
    type: "Constraint",
    meaning: "A hard limit (policy, cost, residency) that designs must respect.",
  },
  {
    type: "Assumption",
    meaning: "A working belief about context that designs and evidence rely on.",
  },
  {
    type: "DesignDecision",
    meaning: "A chosen approach that realizes requirements under constraints.",
  },
  {
    type: "SystemElement",
    meaning: "A concrete part of the architecture that implements a decision.",
  },
  {
    type: "Evidence",
    meaning: "Observed results that support or challenge intent under a context.",
  },
  {
    type: "Verification",
    meaning: "An obligation or method for checking a requirement or decision.",
  },
];

export type RelationStyle = {
  stroke: string;
  strokeDasharray?: string;
  group: "structure" | "dependency" | "policy" | "evidence" | "change";
};

export const RELATION_STYLES: Record<string, RelationStyle> = {
  part_of: { stroke: "#3d3a36", group: "structure" },
  refines: { stroke: "#3d3a36", group: "structure" },
  depends_on: { stroke: "#5f584e", group: "dependency" },
  allocated_to: { stroke: "#5f584e", group: "dependency" },
  implemented_by: { stroke: "#5f584e", group: "dependency" },
  constrains: { stroke: "#8a3b12", strokeDasharray: "6 4", group: "policy" },
  valid_under: { stroke: "#7a7a7a", strokeDasharray: "2 3", group: "evidence" },
  supported_by: { stroke: "#7a7a7a", strokeDasharray: "2 3", group: "evidence" },
  verified_by: { stroke: "#7a7a7a", strokeDasharray: "2 3", group: "evidence" },
  justified_by: { stroke: "#7a7a7a", strokeDasharray: "2 3", group: "evidence" },
  supersedes: { stroke: "#b45309", strokeDasharray: "5 3", group: "change" },
  challenges: { stroke: "#b45309", strokeDasharray: "5 3", group: "change" },
};

export const RELATION_MEANINGS: { type: string; meaning: string }[] = [
  { type: "refines", meaning: "Narrows or elaborates a higher-level intent." },
  { type: "depends_on", meaning: "Requires another entity to hold for validity." },
  { type: "constrains", meaning: "Imposes a binding limit on design or operation." },
  { type: "allocated_to", meaning: "Assigns responsibility to a system element." },
  { type: "implemented_by", meaning: "A decision is realized by a system element." },
  { type: "part_of", meaning: "Structural containment within a larger element." },
  { type: "supported_by", meaning: "Backed by evidence or verification." },
  { type: "verified_by", meaning: "Checked through a verification obligation." },
  { type: "valid_under", meaning: "Evidence is only meaningful under this context." },
  { type: "justified_by", meaning: "Choice is reasoned from another intent entity." },
  { type: "challenges", meaning: "Raises doubt about an assumption or decision." },
  { type: "supersedes", meaning: "Replaces a prior decision or entity." },
];

export const COLUMN_WIDTH = 270;
export const ROW_HEIGHT = 110;
export const SUBGROUP_GAP = 28;
export const LANE_HEADER_OFFSET_Y = -48;
