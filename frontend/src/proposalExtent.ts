import type { IntentEntity, Proposal } from "./api";
import { LANE_HEADERS, laneForEntityType } from "./graphMeta";

export type LaneExtent = {
  column: number;
  label: string;
  count: number;
  keys: string[];
};

export type ProposalTouchSets = {
  operated: string[];
  impacted: string[];
  validationFail: string[];
  /** Union of all three — used for change extent. */
  all: string[];
};

function addPayloadKeys(keys: Set<string>, payload: Record<string, unknown> | undefined) {
  if (!payload) return;
  for (const field of [
    "source_entity_key",
    "target_entity_key",
    "superseded_entity_key",
    "entity_key",
  ]) {
    const value = payload[field];
    if (typeof value === "string" && value) keys.add(value);
  }
}

/** Entity keys targeted by semantic / deterministic operations. */
export function proposalOperatedKeys(
  proposal: Proposal | null | undefined,
): string[] {
  if (!proposal) return [];
  const keys = new Set<string>();
  for (const op of proposal.operations ?? []) {
    if (op.target_entity_key) keys.add(op.target_entity_key);
    addPayloadKeys(keys, op.payload as Record<string, unknown> | undefined);
  }
  return [...keys];
}

/** Entity keys from derived impact analysis (not ops alone). */
export function proposalImpactKeys(
  proposal: Proposal | null | undefined,
): string[] {
  if (!proposal) return [];
  const keys = new Set<string>();
  for (const impact of proposal.impacts ?? []) {
    if (impact.affected_entity_key) keys.add(impact.affected_entity_key);
    if (impact.source_entity_key) keys.add(impact.source_entity_key);
  }
  return [...keys];
}

/** Entity keys cited by FAIL · ERROR validations. */
export function proposalValidationFailKeys(
  proposal: Proposal | null | undefined,
): string[] {
  if (!proposal) return [];
  const keys = new Set<string>();
  for (const validation of proposal.validations ?? []) {
    if (validation.outcome !== "FAIL" || validation.severity !== "ERROR") continue;
    for (const key of validation.affected_entity_keys ?? []) {
      if (key) keys.add(key);
    }
  }
  return [...keys];
}

export function proposalTouchSets(
  proposal: Proposal | null | undefined,
): ProposalTouchSets {
  const operated = proposalOperatedKeys(proposal);
  const impacted = proposalImpactKeys(proposal);
  const validationFail = proposalValidationFailKeys(proposal);
  const all = [...new Set([...operated, ...impacted, ...validationFail])];
  return { operated, impacted, validationFail, all };
}

/** Collect entity keys touched by a proposal (ops, impacts, validations). */
export function proposalTouchKeys(proposal: Proposal | null | undefined): string[] {
  return proposalTouchSets(proposal).all;
}

export function laneExtent(
  entities: IntentEntity[],
  proposal: Proposal | null | undefined,
): LaneExtent[] {
  const byKey = new Map(entities.map((e) => [e.entity_key, e]));
  const touchKeys = proposalTouchKeys(proposal);
  const perLane: Record<number, Set<string>> = {};
  for (const header of LANE_HEADERS) {
    perLane[header.column] = new Set();
  }

  for (const key of touchKeys) {
    const entity = byKey.get(key);
    if (!entity) continue;
    const column = laneForEntityType(entity.entity_type);
    if (!perLane[column]) perLane[column] = new Set();
    perLane[column].add(key);
  }

  return LANE_HEADERS.map((header) => {
    const keys = [...(perLane[header.column] ?? [])];
    return {
      column: header.column,
      label: header.label,
      count: keys.length,
      keys,
    };
  });
}

export function extentSummary(extent: LaneExtent[]): string | null {
  const touched = extent.filter((lane) => lane.count > 0);
  if (touched.length === 0) return null;
  const touchedText = touched
    .map((lane) => `${lane.label} (${lane.count})`)
    .join(" and ");
  const untouched = extent
    .filter((lane) => lane.count === 0)
    .map((lane) => lane.label);
  if (untouched.length === 0) {
    return `Proposal touches ${touchedText}.`;
  }
  return `Proposal touches ${touchedText} — ${untouched.join("/")} unchanged.`;
}
