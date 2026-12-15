import { useEffect, useState } from "react";
import { createPortal } from "react-dom";

import {
  LANE_HEADERS,
  RELATION_MEANINGS,
  RELATION_STYLES,
  TYPE_COLORS,
  TYPE_MEANINGS,
} from "../graphMeta";

type Props = {
  /** Increment to open the legend modal (e.g. from inspect bar). */
  openRequest?: number;
  /** Opens the problem / PoC thesis explainer. */
  onOpenProblem?: () => void;
  /** Opens the System Intent explainer. */
  onOpenExplainer?: () => void;
  /** Opens the Prompt Builder modal. */
  onOpenPrompts?: () => void;
};

export default function GraphLegend({
  openRequest = 0,
  onOpenProblem,
  onOpenExplainer,
  onOpenPrompts,
}: Props) {
  const [open, setOpen] = useState(false);

  useEffect(() => {
    if (openRequest > 0) setOpen(true);
  }, [openRequest]);

  useEffect(() => {
    if (!open) return;
    function onKey(event: KeyboardEvent) {
      if (event.key !== "Escape") return;
      event.stopImmediatePropagation();
      setOpen(false);
    }
    window.addEventListener("keydown", onKey, true);
    return () => window.removeEventListener("keydown", onKey, true);
  }, [open]);

  const modal =
    open && typeof document !== "undefined"
      ? createPortal(
          <div
            className="legend-modal-backdrop"
            role="presentation"
            onClick={() => setOpen(false)}
          >
            <div
              className="legend-modal"
              role="dialog"
              aria-modal="true"
              aria-label="System Intent legend"
              onClick={(event) => event.stopPropagation()}
            >
              <div className="legend-modal-header">
                <h3>How to read System Intent</h3>
                <button
                  type="button"
                  className="graph-inspect-btn"
                  onClick={() => setOpen(false)}
                >
                  Close
                </button>
              </div>
              <p className="panel-lead">
                Left-to-right layers: goals → intent → design → system → proof.
                Select a node to focus its neighborhood. Use{" "}
                <strong>Inspect System Intent</strong> for a full-viewport view.
              </p>

              <div className="legend-columns">
                <div className="legend-block">
                  <h4>Node types</h4>
                  <ul className="legend-list">
                    {TYPE_MEANINGS.map((item) => (
                      <li key={item.type}>
                        <span
                          className="legend-swatch"
                          style={{
                            borderColor: TYPE_COLORS[item.type] ?? "var(--ink)",
                          }}
                        />
                        <div>
                          <strong>{item.type}</strong>
                          <span className="meta">{item.meaning}</span>
                        </div>
                      </li>
                    ))}
                  </ul>
                </div>

                <div className="legend-block">
                  <h4>Edge types</h4>
                  <ul className="legend-list">
                    {RELATION_MEANINGS.map((item) => {
                      const style = RELATION_STYLES[item.type];
                      return (
                        <li key={item.type}>
                          <span
                            className="legend-edge"
                            style={{
                              borderTopColor: style?.stroke ?? "#8a8174",
                              borderTopStyle: style?.strokeDasharray
                                ? "dashed"
                                : "solid",
                            }}
                            aria-hidden
                          />
                          <div>
                            <strong>
                              <code>{item.type}</code>
                            </strong>
                            <span className="meta">{item.meaning}</span>
                          </div>
                        </li>
                      );
                    })}
                  </ul>
                </div>
              </div>
            </div>
          </div>,
          document.body,
        )
      : null;

  return (
    <>
      <section className="graph-legend panel collapsed">
        <div className="legend-compact-row">
          <div className="layer-chip-strip" aria-label="System Intent layers">
            {LANE_HEADERS.map((lane) => (
              <span
                key={lane.column}
                className="layer-chip"
                title={lane.subtitle}
              >
                <strong>{lane.label}</strong>
                <span>{lane.shortSubtitle}</span>
              </span>
            ))}
          </div>
          <div className="legend-compact-actions">
            {onOpenProblem ? (
              <button
                type="button"
                className="legend-open-btn"
                onClick={onOpenProblem}
              >
                Why this PoC?
              </button>
            ) : null}
            {onOpenExplainer ? (
              <button
                type="button"
                className="legend-open-btn"
                onClick={onOpenExplainer}
              >
                What is System Intent?
              </button>
            ) : null}
            <button
              type="button"
              className="legend-open-btn"
              onClick={() => setOpen(true)}
            >
              Legend
            </button>
            {onOpenPrompts ? (
              <button
                type="button"
                className="legend-open-btn"
                onClick={onOpenPrompts}
              >
                Prompts
              </button>
            ) : null}
          </div>
        </div>
      </section>
      {modal}
    </>
  );
}
