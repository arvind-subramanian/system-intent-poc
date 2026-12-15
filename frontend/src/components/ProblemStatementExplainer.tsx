import { useEffect, useState } from "react";
import { createPortal } from "react-dom";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";

import problemStatementDoc from "../content/problem-statement.md?raw";

type Props = {
  /** Increment to open the problem-statement modal (e.g. from Legend row or inspect bar). */
  openRequest?: number;
};

export default function ProblemStatementExplainer({ openRequest = 0 }: Props) {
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

  if (!open || typeof document === "undefined") return null;

  return createPortal(
    <div
      className="legend-modal-backdrop"
      role="presentation"
      onClick={() => setOpen(false)}
    >
      <div
        className="legend-modal explainer-modal"
        role="dialog"
        aria-modal="true"
        aria-label="Why this PoC?"
        onClick={(event) => event.stopPropagation()}
      >
        <div className="legend-modal-header">
          <h3>Why this PoC?</h3>
          <button
            type="button"
            className="graph-inspect-btn"
            onClick={() => setOpen(false)}
          >
            Close
          </button>
        </div>
        <div className="explainer-markdown">
          <ReactMarkdown remarkPlugins={[remarkGfm]}>
            {problemStatementDoc}
          </ReactMarkdown>
        </div>
      </div>
    </div>,
    document.body,
  );
}
