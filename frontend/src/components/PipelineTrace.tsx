import { useEffect, useMemo, useState } from "react";

import type { PipelineStep } from "../api";
import { PIPELINE_SKELETON } from "../demoScenarios";

type DisplayStep = {
  id: string;
  actor: string;
  title: string;
  detail: string;
  status: string;
};

type Props = {
  steps: PipelineStep[];
  running?: boolean;
  interpretationSource?: string | null;
};

function actorLabel(actor: string): string {
  if (actor === "interpreter") return "INTERPRETER";
  if (actor === "human") return "HUMAN";
  return "SYSTEM";
}

function actorClass(actor: string, source?: string | null): string {
  if (actor === "interpreter") {
    return source === "AI_INTERPRETED" ? "actor-ai" : "actor-fixture";
  }
  if (actor === "human") return "actor-human";
  return "actor-system";
}

export default function PipelineTrace({
  steps,
  running = false,
  interpretationSource,
}: Props) {
  const [expanded, setExpanded] = useState(true);

  const displaySteps: DisplayStep[] = useMemo(() => {
    if (running && steps.length === 0) {
      return PIPELINE_SKELETON.map((step) => ({ ...step }));
    }
    return steps;
  }, [running, steps]);

  const blocked = displaySteps.some((s) => s.status === "blocked");
  const blockedStep = displaySteps.find((s) => s.status === "blocked");

  useEffect(() => {
    if (running) {
      setExpanded(true);
      return;
    }
    if (blocked) {
      setExpanded(true);
      return;
    }
    if (steps.length > 0) {
      setExpanded(false);
    }
  }, [running, blocked, steps.length]);

  if (!running && displaySteps.length === 0) {
    return (
      <section className="pipeline-trace pipeline-trace-empty">
        <h2>Interpretation pipeline</h2>
        <p className="panel-lead">
          Click <strong>Interpret & propose</strong> to see each stage.
        </p>
        <p className="panel-lead thesis-line">
          Interpreter grounds meaning in entities. System derives affected intent.
          Human commits baseline.
        </p>
      </section>
    );
  }

  const doneCount = displaySteps.filter((s) => s.status === "done").length;
  const sourceBit =
    interpretationSource === "AI_INTERPRETED"
      ? "LIVE AI"
      : interpretationSource === "FIXTURE"
        ? "FIXTURE"
        : running
          ? "…"
          : "";
  const blockedBit = blockedStep
    ? ` · blocked at ${blockedStep.title}`
    : blocked
      ? " · blocked"
      : " · baseline not modified";
  const summary = running
    ? `Pipeline running…`
    : `Pipeline · ${displaySteps.length} steps${sourceBit ? ` · ${sourceBit}` : ""}${blockedBit}`;

  return (
    <section className={`pipeline-trace ${expanded ? "expanded" : "collapsed"}`}>
      <button
        type="button"
        className="pipeline-trace-summary"
        onClick={() => setExpanded((value) => !value)}
        aria-expanded={expanded}
      >
        <span>{summary}</span>
        <span className="pipeline-trace-toggle">{expanded ? "Collapse" : "Expand"}</span>
      </button>

      {expanded ? (
        <>
          <ol className="pipeline-steps">
            {displaySteps.map((step) => (
              <li
                key={step.id}
                className={`pipeline-step status-${step.status} ${actorClass(
                  step.actor,
                  interpretationSource,
                )}`}
              >
                <div className="pipeline-step-head">
                  <span
                    className={`pipeline-actor ${actorClass(step.actor, interpretationSource)}`}
                  >
                    {actorLabel(step.actor)}
                  </span>
                  <strong>{step.title}</strong>
                  <span className="pipeline-status">{step.status}</span>
                </div>
                <p className="pipeline-detail">{step.detail}</p>
              </li>
            ))}
          </ol>
          {!running && !blocked ? (
            <p className="pipeline-footer">
              Baseline not modified
              {doneCount ? ` · ${doneCount} completed stage(s)` : ""}. Accept is required
              to commit a ChangeProposal into System Intent.
            </p>
          ) : null}
          {blocked ? (
            <p className="pipeline-footer blocked">
              Pipeline stopped — CURRENT baseline was not changed. Impact analysis
              skipped.
            </p>
          ) : null}
        </>
      ) : null}
    </section>
  );
}
