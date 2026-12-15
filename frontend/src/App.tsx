import { useCallback, useEffect, useMemo, useState } from "react";

import {
  decideProposal,
  fetchAwaitingProposals,
  fetchEntity,
  fetchGraph,
  fetchInterpretationMode,
  InterpretFailure,
  setInterpretationMode,
  submitImage,
  submitText,
  type IntentEntity,
  type IntentGraph,
  type IntentRelation,
  type InterpretationMode,
  type InterpretFailureDetail,
  type InterpretResponse,
  type PipelineStep,
  type Proposal,
} from "./api";
import EntityDetail from "./components/EntityDetail";
import EngineeringInputsPanel from "./components/EngineeringInputsPanel";
import GraphLegend from "./components/GraphLegend";
import InterpretationSettingsPanel from "./components/InterpretationSettingsPanel";
import IntentGraphView from "./components/IntentGraph";
import PipelineTrace from "./components/PipelineTrace";
import PromptBuilderPanel from "./components/PromptBuilderPanel";
import ProposalPanel, { type ReviewState } from "./components/ProposalPanel";
import ProblemStatementExplainer from "./components/ProblemStatementExplainer";
import SystemIntentExplainer from "./components/SystemIntentExplainer";
import { laneExtent, proposalTouchSets } from "./proposalExtent";

function toReview(
  result: InterpretResponse,
  entityTypes: Record<string, string>,
): ReviewState {
  return {
    proposal: result.proposal,
    observations: result.observations,
    uncertainties: result.uncertainties,
    interpretationSource: result.interpretation_source,
    artifactFilename: result.artifact.filename,
    structuredGrounding: result.structured_grounding ?? [],
    entityTypes,
  };
}

function proposalToReview(
  proposal: Proposal,
  entityTypes: Record<string, string> = {},
): ReviewState {
  return {
    proposal,
    observations: [proposal.observation],
    uncertainties: [],
    interpretationSource: "FIXTURE",
    entityTypes,
  };
}

function blockedTrace(message: string): PipelineStep[] {
  return [
    {
      id: "persist",
      actor: "system",
      title: "Persist engineering artifact",
      detail: "Artifact persistence attempted.",
      status: "done",
    },
    {
      id: "interpret",
      actor: "interpreter",
      title: "Interpret artifact",
      detail: "Interpretation may have produced drafts.",
      status: "done",
    },
    {
      id: "validate",
      actor: "system",
      title: "Semantic validation",
      detail: message,
      status: "blocked",
    },
  ];
}

export default function App() {
  const [graph, setGraph] = useState<IntentGraph | null>(null);
  const [selectedKey, setSelectedKey] = useState<string | null>(null);
  const [selectedEntity, setSelectedEntity] = useState<IntentEntity | null>(null);
  const [incidentRelations, setIncidentRelations] = useState<IntentRelation[]>([]);
  const [review, setReview] = useState<ReviewState | null>(null);
  const [interpretationMode, setMode] = useState<InterpretationMode>("fixture");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [pipelineTrace, setPipelineTrace] = useState<PipelineStep[]>([]);
  const [pipelineRunning, setPipelineRunning] = useState(false);
  const [graphInspectOpen, setGraphInspectOpen] = useState(false);
  const [legendOpenRequest, setLegendOpenRequest] = useState(0);
  const [problemOpenRequest, setProblemOpenRequest] = useState(0);
  const [explainerOpenRequest, setExplainerOpenRequest] = useState(0);
  const [promptsOpenRequest, setPromptsOpenRequest] = useState(0);
  const [promptsPreferElement, setPromptsPreferElement] = useState(false);
  const [interpretFailed, setInterpretFailed] = useState(false);
  const [interpretFailure, setInterpretFailure] =
    useState<InterpretFailureDetail | null>(null);
  const [promptsStaleHint, setPromptsStaleHint] = useState(false);
  const [promptRefreshToken, setPromptRefreshToken] = useState(0);

  const reloadGraph = useCallback(async () => {
    const data = await fetchGraph();
    setGraph(data);
  }, []);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const [data, awaiting, mode] = await Promise.all([
          fetchGraph(),
          fetchAwaitingProposals(),
          fetchInterpretationMode(),
        ]);
        if (!cancelled) {
          setGraph(data);
          const types = Object.fromEntries(
            data.entities.map((entity) => [entity.entity_key, entity.entity_type]),
          );
          setReview(awaiting[0] ? proposalToReview(awaiting[0], types) : null);
          setMode(mode);
          setLoading(false);
        }
      } catch (err) {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : "Failed to load");
          setLoading(false);
        }
      }
    })();
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    if (!selectedKey) {
      setSelectedEntity(null);
      setIncidentRelations([]);
      return;
    }

    let cancelled = false;
    (async () => {
      try {
        const detail = await fetchEntity(selectedKey);
        if (!cancelled) {
          setSelectedEntity(detail.entity);
          setIncidentRelations(detail.relations);
        }
      } catch (err) {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : "Failed to load entity");
        }
      }
    })();

    return () => {
      cancelled = true;
    };
  }, [selectedKey]);

  useEffect(() => {
    if (!graphInspectOpen) return;
    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";

    function onKey(event: KeyboardEvent) {
      if (event.key === "Escape") {
        setGraphInspectOpen(false);
      }
    }
    window.addEventListener("keydown", onKey);
    return () => {
      document.body.style.overflow = previousOverflow;
      window.removeEventListener("keydown", onKey);
    };
  }, [graphInspectOpen]);

  useEffect(() => {
    if (graphInspectOpen) return;

    function onKey(event: KeyboardEvent) {
      if (event.key !== "f" && event.key !== "F") return;
      const target = event.target as HTMLElement | null;
      if (
        target &&
        (target.tagName === "INPUT" ||
          target.tagName === "TEXTAREA" ||
          target.tagName === "SELECT" ||
          target.isContentEditable)
      ) {
        return;
      }
      event.preventDefault();
      setGraphInspectOpen(true);
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [graphInspectOpen]);

  const baselineLabel = useMemo(() => {
    if (!graph) return "";
    return `Baseline ${graph.baseline.version} · ${graph.baseline.status}`;
  }, [graph]);

  const entityTypes = useMemo(() => {
    if (!graph) return {};
    return Object.fromEntries(
      graph.entities.map((entity) => [entity.entity_key, entity.entity_type]),
    );
  }, [graph]);

  async function handleModeChange(mode: InterpretationMode) {
    setBusy(true);
    setError(null);
    setPipelineTrace([]);
    setPipelineRunning(false);
    try {
      const updated = await setInterpretationMode(mode);
      setMode(updated);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to set mode");
    } finally {
      setBusy(false);
    }
  }

  async function runInterpret(
    action: () => Promise<InterpretResponse>,
  ): Promise<void> {
    setBusy(true);
    setError(null);
    setInterpretFailed(false);
    setInterpretFailure(null);
    setReview(null);
    setPipelineRunning(true);
    setPipelineTrace([]);
    try {
      const result = await action();
      const types = Object.fromEntries(
        (graph?.entities ?? []).map((entity) => [
          entity.entity_key,
          entity.entity_type,
        ]),
      );
      // Prefer types from claims / current graph; reload may change baseline later.
      for (const claim of result.structured_grounding ?? []) {
        if (claim.entity_key && claim.entity_type) {
          types[claim.entity_key] = claim.entity_type;
        }
      }
      setReview(toReview(result, types));
      setPipelineTrace(result.pipeline_trace ?? []);
      await reloadGraph();
    } catch (err) {
      if (err instanceof InterpretFailure) {
        setInterpretFailure(err.failure);
        setInterpretFailed(true);
        setError(err.failure.title);
        setPipelineTrace(
          err.failure.pipeline_trace?.length
            ? err.failure.pipeline_trace
            : blockedTrace(err.failure.detail),
        );
        setReview(null);
      } else {
        const message = err instanceof Error ? err.message : "Submit failed";
        setError(message);
        setInterpretFailed(true);
        setInterpretFailure(null);
        setPipelineTrace(blockedTrace(message));
        setReview(null);
      }
    } finally {
      setPipelineRunning(false);
      setBusy(false);
    }
  }

  async function handleSubmitText(text: string) {
    await runInterpret(() => submitText(text));
  }

  async function handleSubmitImage(file: File) {
    await runInterpret(() => submitImage(file));
  }

  async function handleDecide(decision: "ACCEPT" | "REJECT") {
    if (!review?.proposal) return;
    setBusy(true);
    setError(null);
    try {
      const result = await decideProposal(review.proposal.id, decision);
      setReview(proposalToReview(result.proposal, entityTypes));
      const version = result.baseline?.version ?? null;
      setPipelineTrace((current) => [
        ...current.filter((step) => step.id !== "human_decision"),
        {
          id: "human_decision",
          actor: "human",
          title: "Human decision applied",
          detail:
            decision === "ACCEPT"
              ? `Human ACCEPTED. New CURRENT baseline${version ? ` ${version}` : ""}.`
              : "Human REJECTED. Proposal discarded; baseline unchanged.",
          status: "done",
        },
      ]);
      await reloadGraph();
      if (decision === "ACCEPT") {
        setPromptsStaleHint(true);
        setPromptRefreshToken((n) => n + 1);
      }
      if (selectedKey) {
        const detail = await fetchEntity(selectedKey);
        setSelectedEntity(detail.entity);
        setIncidentRelations(detail.relations);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Decision failed");
    } finally {
      setBusy(false);
    }
  }

  const touchSets = useMemo(
    () => proposalTouchSets(review?.proposal),
    [review],
  );

  const extentByLane = useMemo(
    () => (graph ? laneExtent(graph.entities, review?.proposal) : []),
    [graph, review],
  );

  const awaitingReview = review?.proposal?.status === "AWAITING_REVIEW";

  if (loading) {
    return <div className="loading">Loading System Intent…</div>;
  }

  if (!graph) {
    return <div className="error">{error ?? "No System Intent available."}</div>;
  }

  const graphView = (
    <IntentGraphView
      entities={graph.entities}
      relations={graph.relations}
      selectedKey={selectedKey}
      operatedKeys={touchSets.operated}
      impactedKeys={touchSets.impacted}
      validationFailKeys={touchSets.validationFail}
      extentByLane={extentByLane}
      impactDiffDefault={awaitingReview && touchSets.all.length > 0}
      onSelect={setSelectedKey}
      expanded={graphInspectOpen}
      onExpand={() => setGraphInspectOpen(true)}
      onCollapse={() => setGraphInspectOpen(false)}
    />
  );

  return (
    <div className="app">
      <header className="topbar">
        <div>
          <h1>System Intent</h1>
          <p>Slice 3.5 · interpretation boundary</p>
        </div>
        <div className="topbar-right">
          <div
            className="mode-segmented"
            role="group"
            aria-label="Interpretation mode"
          >
            <button
              type="button"
              className={interpretationMode === "live" ? "active" : ""}
              aria-pressed={interpretationMode === "live"}
              disabled={busy}
              onClick={() => handleModeChange("live")}
            >
              Live AI
            </button>
            <button
              type="button"
              className={interpretationMode === "fixture" ? "active" : ""}
              aria-pressed={interpretationMode === "fixture"}
              disabled={busy}
              onClick={() => handleModeChange("fixture")}
            >
              Fixture
            </button>
          </div>
          <InterpretationSettingsPanel
            mode={interpretationMode}
            disabled={busy}
            onError={(message) => setError(message)}
          />
          <div className="baseline-meta">{baselineLabel}</div>
        </div>
      </header>
      {error ? (
        <div className={`error ${interpretFailure ? "error-soft" : ""}`}>
          {error}
        </div>
      ) : null}
      <div className={`workspace three-pane ${graphInspectOpen ? "inspect-hidden" : ""}`}>
        <EngineeringInputsPanel
          disabled={busy}
          interpretationMode={interpretationMode}
          onSubmitText={handleSubmitText}
          onSubmitImage={handleSubmitImage}
        />
        <div className="center-pane">
          <div className="center-pane-heading">
            <h2>System Intent</h2>
            <p>Current baseline · what the system is meant to be</p>
          </div>
          <PipelineTrace
            steps={pipelineTrace}
            running={pipelineRunning}
            interpretationSource={
              review?.interpretationSource ??
              interpretFailure?.interpretation_source
            }
          />
          {promptsStaleHint ? (
            <p className="prompt-stale-hint meta">
              Baseline updated — existing prompts may be stale.{" "}
              <button
                type="button"
                className="linkish"
                onClick={() => {
                  setPromptsPreferElement(false);
                  setPromptsOpenRequest((n) => n + 1);
                }}
              >
                Open Prompts
              </button>
            </p>
          ) : null}
          {!graphInspectOpen ? graphView : <div className="graph-pane graph-pane-placeholder" />}
          <EntityDetail
            entity={selectedEntity}
            relations={incidentRelations}
            onOpenElementPrompts={() => {
              setPromptsPreferElement(true);
              setPromptsOpenRequest((n) => n + 1);
            }}
          />
          <GraphLegend
            openRequest={legendOpenRequest}
            onOpenProblem={() => setProblemOpenRequest((n) => n + 1)}
            onOpenExplainer={() => setExplainerOpenRequest((n) => n + 1)}
            onOpenPrompts={() => {
              setPromptsPreferElement(false);
              setPromptsOpenRequest((n) => n + 1);
            }}
          />
        </div>
        <ProposalPanel
          review={review}
          busy={busy}
          waiting={pipelineRunning}
          failed={interpretFailed}
          failure={interpretFailure}
          onDecide={handleDecide}
          onSelectEntity={setSelectedKey}
        />
      </div>

      <ProblemStatementExplainer openRequest={problemOpenRequest} />
      <SystemIntentExplainer openRequest={explainerOpenRequest} />
      <PromptBuilderPanel
        openRequest={promptsOpenRequest}
        refreshToken={promptRefreshToken}
        selectedEntityKey={selectedEntity?.entity_key ?? null}
        selectedEntityType={selectedEntity?.entity_type ?? null}
        preferElementScope={promptsPreferElement}
      />

      {graphInspectOpen ? (
        <div
          className="graph-inspect-overlay"
          role="dialog"
          aria-modal="true"
          aria-label="System Intent"
        >
          <div className="graph-inspect-bar">
            <div>
              <strong>System Intent</strong>
              <span className="meta">{baselineLabel}</span>
            </div>
            <div className="graph-inspect-bar-actions">
              <button
                type="button"
                className="legend-open-btn"
                onClick={() => setProblemOpenRequest((n) => n + 1)}
              >
                Why this PoC?
              </button>
              <button
                type="button"
                className="legend-open-btn"
                onClick={() => setExplainerOpenRequest((n) => n + 1)}
              >
                What is System Intent?
              </button>
              <button
                type="button"
                className="legend-open-btn"
                onClick={() => setLegendOpenRequest((n) => n + 1)}
              >
                Legend
              </button>
              <button
                type="button"
                className="legend-open-btn"
                onClick={() => {
                  setPromptsPreferElement(false);
                  setPromptsOpenRequest((n) => n + 1);
                }}
              >
                Prompts
              </button>
              <span className="meta">Esc to close</span>
              <button
                type="button"
                className="graph-inspect-btn"
                onClick={() => setGraphInspectOpen(false)}
              >
                Close
              </button>
            </div>
          </div>
          <div className="graph-inspect-canvas">{graphView}</div>
          <div className="graph-inspect-selection">
            {selectedEntity ? (
              <p>
                <code>{selectedEntity.entity_key}</code>
                <span className="meta"> · {selectedEntity.entity_type}</span>
                <span> — {selectedEntity.title}</span>
              </p>
            ) : (
              <p className="meta">
                Select a node to inspect · lane headers and Change extent still work
              </p>
            )}
          </div>
        </div>
      ) : null}
    </div>
  );
}
