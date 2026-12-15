import { useEffect, useState, type ReactNode } from "react";

import type {
  GroundingClaim,
  Impact,
  InterpretFailureDetail,
  Observation,
  Proposal,
  Uncertainty,
} from "../api";

export type ReviewState = {
  proposal: Proposal | null;
  observations: Observation[];
  uncertainties: Uncertainty[];
  interpretationSource: string;
  artifactFilename?: string;
  structuredGrounding?: GroundingClaim[];
  entityTypes?: Record<string, string>;
};

type Props = {
  review: ReviewState | null;
  busy?: boolean;
  waiting?: boolean;
  failed?: boolean;
  failure?: InterpretFailureDetail | null;
  onDecide: (decision: "ACCEPT" | "REJECT") => Promise<void>;
  onSelectEntity?: (entityKey: string | null) => void;
};

type SectionKey =
  | "observed"
  | "grounding"
  | "ops"
  | "impacts"
  | "ruleOps"
  | "validation"
  | "uncertainties";

function sourceLabel(source: string): string {
  if (source === "AI_INTERPRETED") return "AI INTERPRETED";
  if (source === "FIXTURE") return "FIXTURE";
  return source;
}

function formatValue(value: unknown): string {
  if (value === null || value === undefined) return "—";
  if (typeof value === "string") return value;
  return JSON.stringify(value);
}

function shortField(field: string | null | undefined): string {
  if (!field) return "value";
  const parts = field.split(".");
  return parts[parts.length - 1] || field;
}

function truncate(text: string, max = 96): string {
  const trimmed = text.trim();
  if (trimmed.length <= max) return trimmed;
  return `${trimmed.slice(0, max - 1)}…`;
}

function bucketImpacts(
  impacts: Impact[],
  entityTypes: Record<string, string>,
): { label: string; items: Impact[] }[] {
  const groups: Record<string, Impact[]> = {
    Requirements: [],
    Constraints: [],
    Design: [],
    Evidence: [],
    Other: [],
  };
  for (const impact of impacts) {
    const etype = entityTypes[impact.affected_entity_key] ?? "";
    if (etype === "Requirement") groups.Requirements.push(impact);
    else if (etype === "Constraint") groups.Constraints.push(impact);
    else if (etype === "DesignDecision") groups.Design.push(impact);
    else if (etype === "Evidence" || etype === "Verification")
      groups.Evidence.push(impact);
    else groups.Other.push(impact);
  }
  return Object.entries(groups)
    .filter(([, items]) => items.length > 0)
    .map(([label, items]) => ({ label, items }));
}

function impactSummaryLine(
  impacts: Impact[],
  entityTypes: Record<string, string>,
): string {
  if (impacts.length === 0) return "0 impacts";
  const buckets = bucketImpacts(impacts, entityTypes);
  const parts = buckets.map((b) => `${b.items.length} ${b.label}`);
  return `${impacts.length} impacts · ${parts.join(" · ")}`;
}

function ProposalSection({
  title,
  badge,
  badgeClass,
  summary,
  open,
  onToggle,
  children,
}: {
  title: string;
  badge?: string;
  badgeClass?: string;
  summary: string;
  open: boolean;
  onToggle: () => void;
  children: ReactNode;
}) {
  return (
    <section className={`proposal-section ${open ? "open" : ""}`}>
      <button
        type="button"
        className="proposal-section-toggle"
        aria-expanded={open}
        onClick={onToggle}
      >
        <span className="proposal-section-title-row">
          <strong>{title}</strong>
          {badge ? (
            <span className={`provenance-badge ${badgeClass ?? ""}`}>{badge}</span>
          ) : null}
        </span>
        <span className="proposal-section-summary">{summary}</span>
        <span className="proposal-section-chevron" aria-hidden>
          {open ? "▾" : "▸"}
        </span>
      </button>
      {open ? <div className="proposal-section-body">{children}</div> : null}
    </section>
  );
}

function GroundingContent({ claims }: { claims: GroundingClaim[] }) {
  const [showPayload, setShowPayload] = useState(false);
  const isNone = claims.length === 0 || (claims.length === 1 && claims[0]?.kind === "NONE");

  return (
    <>
      <p className="meta grounding-role">
        What the artifact appears to mean — entity-grounded claims, not blast radius.
      </p>
      {isNone ? (
        <p className="empty">None.</p>
      ) : (
        <ul className="relations grounding-list">
          {claims.map((claim, index) => (
            <li key={`${claim.kind}-${claim.entity_key}-${index}`}>
              <p className="canonical">{claim.summary}</p>
              {claim.entity_type ? (
                <p className="meta">
                  type: {claim.entity_type}
                  {claim.field ? ` · ${claim.field}` : ""}
                </p>
              ) : null}
            </li>
          ))}
        </ul>
      )}
      {!isNone && claims.length > 0 ? (
        <button
          type="button"
          className="linkish"
          onClick={() => setShowPayload((v) => !v)}
        >
          {showPayload ? "Hide raw claims" : "Show raw claims"}
        </button>
      ) : null}
      {showPayload ? (
        <pre className="grounding-raw">{JSON.stringify(claims, null, 2)}</pre>
      ) : null}
    </>
  );
}

function AffectedIntentContent({
  impacts,
  entityTypes,
}: {
  impacts: Impact[];
  entityTypes: Record<string, string>;
}) {
  const buckets = bucketImpacts(impacts, entityTypes);
  return (
    <>
      <p className="meta grounding-role">
        What follows if grounding is accepted — derived from graph edges, not the model.
      </p>
      {impacts.length === 0 ? (
        <p className="empty">
          No requirements or constraints implicated — no semantic delta closed over the
          graph.
        </p>
      ) : (
        buckets.map((bucket) => (
          <div key={bucket.label} className="impact-bucket">
            <h4>{bucket.label}</h4>
            <ul className="relations impact-list">
              {bucket.items.map((impact) => (
                <li key={impact.id}>
                  <div>
                    <span className={`impact-type ${impact.impact_type.toLowerCase()}`}>
                      {impact.impact_type}
                    </span>{" "}
                    <code>{impact.affected_entity_key}</code>
                  </div>
                  <p className="canonical">{impact.explanation}</p>
                  <p className="meta path">
                    path: {impact.reasoning_path.join(" → ")}
                  </p>
                </li>
              ))}
            </ul>
          </div>
        ))
      )}
    </>
  );
}

function defaultOpenState(opts: {
  hasFails: boolean;
  observationOnly?: boolean;
}): Record<SectionKey, boolean> {
  if (opts.observationOnly) {
    return {
      observed: false,
      grounding: false,
      ops: false,
      impacts: false,
      ruleOps: false,
      validation: false,
      uncertainties: false,
    };
  }
  return {
    observed: false,
    grounding: false,
    ops: false,
    impacts: true,
    ruleOps: false,
    validation: opts.hasFails,
    uncertainties: false,
  };
}

export default function ProposalPanel({
  review,
  busy,
  waiting,
  failed,
  failure,
  onDecide,
  onSelectEntity,
}: Props) {
  const [openSections, setOpenSections] = useState<Record<SectionKey, boolean>>(
    () => defaultOpenState({ hasFails: false }),
  );

  const proposalId = review?.proposal?.id ?? null;
  const observationOnly = Boolean(review && !review.proposal);
  const validations = review?.proposal?.validations ?? [];
  const hasFails = validations.some(
    (v) => v.outcome === "FAIL" && v.severity === "ERROR",
  );

  useEffect(() => {
    if (!review) return;
    setOpenSections(defaultOpenState({ hasFails, observationOnly }));
  }, [proposalId, hasFails, observationOnly, review]);

  function toggle(key: SectionKey) {
    setOpenSections((current) => ({ ...current, [key]: !current[key] }));
  }

  if (!review) {
    if (waiting) {
      return (
        <aside className="panel proposal-pane">
          <h2>Interpretation</h2>
          <p className="empty waiting">
            Interpreting artifact… result will appear here.
          </p>
        </aside>
      );
    }

    if (failed && failure) {
      const claim = failure.claim;
      return (
        <aside className="panel proposal-pane validation-gate">
          <div className="proposal-scroll">
            <h2>Interpretation blocked</h2>
            <h3>Semantic validation blocked</h3>
            <span className="provenance-badge deterministic">DETERMINISTIC · SYSTEM</span>
            <p className="canonical">{failure.title}</p>

            {failure.observation_summaries?.length ? (
              <>
                <h3>What was observed?</h3>
                <span
                  className={`provenance-badge ${
                    failure.interpretation_source === "AI_INTERPRETED"
                      ? "ai"
                      : "fixture"
                  }`}
                >
                  {sourceLabel(failure.interpretation_source ?? "FIXTURE")}
                </span>
                {failure.observation_summaries.map((summary) => (
                  <p key={summary} className="canonical">
                    {summary}
                  </p>
                ))}
              </>
            ) : null}

            {failure.structured_grounding?.length ? (
              <>
                <h3>Structured grounding</h3>
                <span className="provenance-badge interpreter">INTERPRETER</span>
                <GroundingContent claims={failure.structured_grounding} />
              </>
            ) : null}

            {claim ? (
              <>
                <h3>Claimed change</h3>
                <p className="canonical">
                  <code>{claim.entity_key}</code>
                  {" · "}
                  {shortField(claim.field)}
                  {" · claimed "}
                  {formatValue(claim.claimed_old)} → {formatValue(claim.claimed_new)}
                </p>
                <h3>Baseline fact</h3>
                <p className="canonical">
                  CURRENT has {formatValue(claim.baseline_value)}
                </p>
              </>
            ) : (
              <p className="meta">{failure.detail}</p>
            )}

            <h3>Implication</h3>
            <p className="canonical">
              No change proposal — impact overlays were not computed; Accept is not
              offered.
            </p>
            <p className="meta thesis-line">{failure.thesis}</p>
            {failure.next_step ? (
              <p className="cta-helper next-step">{failure.next_step}</p>
            ) : null}
            <p className="meta">Technical: {failure.detail}</p>
          </div>
        </aside>
      );
    }

    let message =
      "No proposal yet. Choose an artifact and click Interpret & propose.";
    if (failed) {
      message = "Interpretation failed — no new proposal.";
    }
    return (
      <aside className="panel proposal-pane">
        <h2>Change proposal</h2>
        <p className="empty">{message}</p>
      </aside>
    );
  }

  const {
    proposal,
    observations,
    uncertainties,
    interpretationSource,
    artifactFilename,
    structuredGrounding = [],
    entityTypes = {},
  } = review;
  const primaryObservation = proposal?.observation ?? observations[0];
  const claims = structuredGrounding;
  const claimCount = claims.filter((claim) => claim.kind !== "NONE").length;
  const sourceClass =
    interpretationSource === "AI_INTERPRETED" ? "ai" : "fixture";

  if (!proposal) {
    return (
      <aside className="panel proposal-pane">
        <div className="proposal-scroll">
          <div className="proposal-header">
            <h2>Interpretation result</h2>
            <span className={`provenance-badge ${sourceClass}`}>
              {sourceLabel(interpretationSource)}
            </span>
          </div>

          <div className="proposal-brief">
            <p className="canonical">
              {primaryObservation?.summary ??
                "Interpretation complete — no semantic change proposed."}
            </p>
            <p className="meta thesis-line">No change proposal — baseline unchanged.</p>
          </div>

          <ProposalSection
            title="Observed"
            summary={
              primaryObservation
                ? `${truncate(primaryObservation.summary, 72)} · ${primaryObservation.observation_type}`
                : "No observation"
            }
            open={openSections.observed}
            onToggle={() => toggle("observed")}
          >
            {primaryObservation ? (
              <>
                <p className="canonical">{primaryObservation.summary}</p>
                <p className="meta">
                  {primaryObservation.observation_type} · confidence{" "}
                  {primaryObservation.confidence}
                </p>
                {artifactFilename ? (
                  <p className="meta">Source: {artifactFilename}</p>
                ) : null}
              </>
            ) : (
              <p className="empty">No observation recorded.</p>
            )}
          </ProposalSection>

          <ProposalSection
            title="Structured grounding"
            badge="INTERPRETER"
            badgeClass="interpreter"
            summary={claimCount === 0 ? "none" : `${claimCount} claims`}
            open={openSections.grounding}
            onToggle={() => toggle("grounding")}
          >
            <GroundingContent claims={claims} />
          </ProposalSection>

          <ProposalSection
            title="Uncertainties"
            summary={
              uncertainties.length === 0
                ? "none"
                : `${uncertainties.length} recorded`
            }
            open={openSections.uncertainties}
            onToggle={() => toggle("uncertainties")}
          >
            {uncertainties.length === 0 ? (
              <p className="empty">No uncertainties recorded.</p>
            ) : (
              <ul className="relations">
                {uncertainties.map((item) => (
                  <li key={item.summary}>
                    <p className="canonical">{item.summary}</p>
                  </li>
                ))}
              </ul>
            )}
          </ProposalSection>

          <ProposalSection
            title="Affected System Intent"
            badge="DETERMINISTIC · SYSTEM"
            badgeClass="deterministic"
            summary="0 impacts"
            open={openSections.impacts}
            onToggle={() => toggle("impacts")}
          >
            <AffectedIntentContent impacts={[]} entityTypes={entityTypes} />
          </ProposalSection>
        </div>
      </aside>
    );
  }

  const decided = proposal.status !== "AWAITING_REVIEW";
  const agentOps = proposal.operations.filter(
    (operation) => operation.origin === "AGENT_INTERPRETATION",
  );
  const ruleOps = proposal.operations.filter(
    (operation) => operation.origin === "DETERMINISTIC_RULE",
  );
  const impacts = proposal.impacts ?? [];
  const failCount = validations.filter(
    (v) => v.outcome === "FAIL" && v.severity === "ERROR",
  ).length;
  const blockers = validations.filter(
    (v) => v.outcome === "FAIL" && v.severity === "ERROR",
  );
  const briefText =
    proposal.summary?.trim() ||
    primaryObservation?.summary ||
    "Change proposal awaiting review.";

  function focusBlocker(validation: (typeof blockers)[number]) {
    setOpenSections((current) => ({ ...current, validation: true }));
    const key = validation.affected_entity_keys?.[0];
    if (key && onSelectEntity) onSelectEntity(key);
  }

  const observedSummaryParts = [
    primaryObservation ? truncate(primaryObservation.summary, 64) : "No observation",
    primaryObservation?.observation_type,
    primaryObservation != null ? `conf ${primaryObservation.confidence}` : null,
    artifactFilename ? artifactFilename : null,
  ].filter(Boolean);

  return (
    <aside className="panel proposal-pane has-decision">
      <div className="proposal-scroll">
        <div className="proposal-header">
          <h2>Change proposal</h2>
          <p className="status-pill">{proposal.status}</p>
          <span className={`provenance-badge ${sourceClass}`}>
            {sourceLabel(interpretationSource)}
          </span>
        </div>

        <div className="proposal-brief">
          <p className="canonical">{briefText}</p>
          <div className="proposal-brief-chips">
            <span className="proposal-chip">{agentOps.length} ops</span>
            <span className="proposal-chip">{impacts.length} impacts</span>
            <span className="proposal-chip">
              {validations.length} validations
              {failCount > 0 ? ` · ${failCount} fail` : ""}
            </span>
          </div>
          {blockers.length > 0 ? (
            <div className="proposal-blockers">
              <strong>Blockers</strong>
              <ul>
                {blockers.map((validation) => (
                  <li key={validation.id}>
                    <button
                      type="button"
                      className="blocker-link"
                      onClick={() => focusBlocker(validation)}
                    >
                      <span className="validation-outcome fail">FAIL</span>{" "}
                      <code>{validation.rule_id}</code>
                      {validation.code ? (
                        <>
                          {" "}
                          · <code>{validation.code}</code>
                        </>
                      ) : null}
                    </button>
                    <p className="meta">{validation.message}</p>
                  </li>
                ))}
              </ul>
            </div>
          ) : null}
          <p className="meta thesis-line">Baseline unchanged until Accept.</p>
        </div>

        <ProposalSection
          title="Observed"
          badge={sourceLabel(interpretationSource)}
          badgeClass={sourceClass}
          summary={observedSummaryParts.join(" · ")}
          open={openSections.observed}
          onToggle={() => toggle("observed")}
        >
          {primaryObservation ? (
            <>
              <p className="canonical">{primaryObservation.summary}</p>
              <p className="meta">
                {primaryObservation.observation_type} · confidence{" "}
                {primaryObservation.confidence}
              </p>
              {artifactFilename ? (
                <p className="meta">Source: {artifactFilename}</p>
              ) : null}
            </>
          ) : (
            <p className="empty">No observation recorded.</p>
          )}
        </ProposalSection>

        <ProposalSection
          title="Structured grounding"
          badge="INTERPRETER"
          badgeClass="interpreter"
          summary={claimCount === 0 ? "none" : `${claimCount} claims`}
          open={openSections.grounding}
          onToggle={() => toggle("grounding")}
        >
          <GroundingContent claims={claims} />
        </ProposalSection>

        <ProposalSection
          title="Semantic operations"
          badge="INTERPRETER"
          badgeClass="interpreter"
          summary={`${agentOps.length} interpreter ops`}
          open={openSections.ops}
          onToggle={() => toggle("ops")}
        >
          {agentOps.length === 0 ? (
            <p className="empty">No interpreter operations.</p>
          ) : (
            <ul className="relations">
              {agentOps.map((operation) => (
                <li key={operation.id}>
                  <div>
                    <strong>{operation.operation_type}</strong>{" "}
                    <code>{operation.target_entity_key}</code>
                  </div>
                  <div className="meta">origin: {operation.origin}</div>
                  {operation.rationale ? (
                    <p className="canonical">{operation.rationale}</p>
                  ) : null}
                </li>
              ))}
            </ul>
          )}
        </ProposalSection>

        <ProposalSection
          title="Affected System Intent"
          badge="DETERMINISTIC · SYSTEM"
          badgeClass="deterministic"
          summary={impactSummaryLine(impacts, entityTypes)}
          open={openSections.impacts}
          onToggle={() => toggle("impacts")}
        >
          <AffectedIntentContent impacts={impacts} entityTypes={entityTypes} />
        </ProposalSection>

        {ruleOps.length > 0 ? (
          <ProposalSection
            title="Deterministic operations"
            badge="DETERMINISTIC"
            badgeClass="deterministic"
            summary={`${ruleOps.length} rule ops`}
            open={openSections.ruleOps}
            onToggle={() => toggle("ruleOps")}
          >
            <ul className="relations">
              {ruleOps.map((operation) => (
                <li key={operation.id}>
                  <div>
                    <strong>{operation.operation_type}</strong>{" "}
                    <code>{operation.target_entity_key}</code>
                  </div>
                  <div className="meta">origin: {operation.origin}</div>
                </li>
              ))}
            </ul>
          </ProposalSection>
        ) : null}

        <ProposalSection
          title="Deterministic validation"
          badge="DETERMINISTIC"
          badgeClass="deterministic"
          summary={
            validations.length === 0
              ? "no results"
              : `${validations.length} rules${failCount > 0 ? ` · ${failCount} fail` : ""}`
          }
          open={openSections.validation}
          onToggle={() => toggle("validation")}
        >
          {validations.length === 0 ? (
            <p className="empty">No validation results.</p>
          ) : (
            <ul className="relations validation-list">
              {validations.map((validation) => (
                <li
                  key={validation.id}
                  className={
                    validation.outcome === "FAIL" && validation.severity === "ERROR"
                      ? "validation-fail"
                      : ""
                  }
                >
                  <div>
                    <span
                      className={`validation-outcome ${validation.outcome.toLowerCase()}`}
                    >
                      {validation.outcome}
                    </span>{" "}
                    <code>{validation.rule_id}</code> · <code>{validation.code}</code>
                    <span className="meta"> · {validation.severity}</span>
                  </div>
                  <p className="canonical">{validation.message}</p>
                  {validation.affected_entity_keys.length > 0 ? (
                    <p className="meta">
                      affected: {validation.affected_entity_keys.join(", ")}
                    </p>
                  ) : null}
                </li>
              ))}
            </ul>
          )}
        </ProposalSection>
      </div>

      <div className="decision-actions sticky">
        <span className="provenance-badge human">HUMAN DECISION</span>
        {!decided ? (
          <>
            {blockers.length > 0 ? (
              <p className="meta accept-soft-gate">
                Validation failed — review blockers before Accept.
              </p>
            ) : null}
            <button
              type="button"
              className="btn-primary accept"
              disabled={busy}
              onClick={() => onDecide("ACCEPT")}
            >
              Accept into baseline
            </button>
            <button
              type="button"
              className="btn-secondary reject"
              disabled={busy}
              onClick={() => onDecide("REJECT")}
            >
              Reject
            </button>
          </>
        ) : (
          <p className="meta">Decision recorded. Submit another note to continue.</p>
        )}
      </div>
    </aside>
  );
}
