import { useCallback, useEffect, useState } from "react";
import { createPortal } from "react-dom";

import {
  buildPrompt,
  fetchPrompt,
  listPrompts,
  type PromptArtifact,
  type PromptListItem,
  type PromptMode,
  type PromptScopeType,
} from "../api";

type Props = {
  openRequest?: number;
  refreshToken?: number;
  /** When set and type is SystemElement, element scope is available. */
  selectedEntityKey?: string | null;
  selectedEntityType?: string | null;
  /** Prefer opening on SYSTEM_ELEMENT when request increments. */
  preferElementScope?: boolean;
};

export default function PromptBuilderPanel({
  openRequest = 0,
  refreshToken = 0,
  selectedEntityKey = null,
  selectedEntityType = null,
  preferElementScope = false,
}: Props) {
  const [open, setOpen] = useState(false);
  const elementAvailable =
    Boolean(selectedEntityKey) && selectedEntityType === "SystemElement";
  const [scopeType, setScopeType] = useState<PromptScopeType>("SYSTEM");
  const [mode, setMode] = useState<PromptMode>("CURRENT_STATE");
  const [taskText, setTaskText] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [active, setActive] = useState<PromptArtifact | null>(null);
  const [history, setHistory] = useState<PromptListItem[]>([]);

  useEffect(() => {
    if (openRequest > 0) {
      setOpen(true);
      if (preferElementScope && elementAvailable) {
        setScopeType("SYSTEM_ELEMENT");
      }
    }
  }, [openRequest, preferElementScope, elementAvailable]);

  useEffect(() => {
    if (!elementAvailable && scopeType === "SYSTEM_ELEMENT") {
      setScopeType("SYSTEM");
    }
  }, [elementAvailable, scopeType]);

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

  const scopeEntityKey =
    scopeType === "SYSTEM_ELEMENT" ? selectedEntityKey : null;

  const loadHistory = useCallback(async () => {
    try {
      const items = await listPrompts({
        scope_type: scopeType,
        scope_entity_key: scopeEntityKey ?? undefined,
      });
      setHistory(items.slice(0, 5));
    } catch {
      /* ignore */
    }
  }, [scopeType, scopeEntityKey]);

  useEffect(() => {
    if (!open) return;
    setActive(null);
    void loadHistory();
  }, [open, loadHistory, refreshToken]);

  async function handleGenerate() {
    setBusy(true);
    setError(null);
    try {
      const artifact = await buildPrompt({
        scope_type: scopeType,
        scope_entity_key: scopeEntityKey,
        prompt_mode: mode,
        task_text: taskText.trim() || null,
      });
      setActive(artifact);
      await loadHistory();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Prompt build failed");
    } finally {
      setBusy(false);
    }
  }

  async function handleSelect(promptKey: string) {
    setBusy(true);
    setError(null);
    try {
      setActive(await fetchPrompt(promptKey));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load prompt");
    } finally {
      setBusy(false);
    }
  }

  async function handleCopy() {
    if (!active?.content) return;
    try {
      await navigator.clipboard.writeText(active.content);
    } catch {
      setError("Clipboard copy failed");
    }
  }

  if (!open || typeof document === "undefined") return null;

  return createPortal(
    <div
      className="legend-modal-backdrop"
      role="presentation"
      onClick={() => setOpen(false)}
    >
      <div
        className="legend-modal prompt-modal"
        role="dialog"
        aria-modal="true"
        aria-label="Generate prompts"
        onClick={(event) => event.stopPropagation()}
      >
        <div className="legend-modal-header">
          <h3>Prompts from System Intent</h3>
          <button
            type="button"
            className="graph-inspect-btn"
            onClick={() => setOpen(false)}
          >
            Close
          </button>
        </div>
        <p className="panel-lead">
          Deterministic compile from the accepted baseline. Downstream agents
          consume these prompts; they are not authoritative System Intent.
        </p>

        <div className="prompt-builder-controls">
          <label>
            Scope
            <select
              value={scopeType}
              disabled={busy}
              onChange={(event) =>
                setScopeType(event.target.value as PromptScopeType)
              }
            >
              <option value="SYSTEM">Complete system</option>
              <option value="SYSTEM_ELEMENT" disabled={!elementAvailable}>
                {elementAvailable
                  ? `SystemElement · ${selectedEntityKey}`
                  : "SystemElement (select an SE node first)"}
              </option>
            </select>
          </label>
          <label>
            Mode
            <select
              value={mode}
              disabled={busy}
              onChange={(event) => setMode(event.target.value as PromptMode)}
            >
              <option value="CURRENT_STATE">CURRENT_STATE</option>
              <option value="DELTA_UPDATE">DELTA_UPDATE</option>
            </select>
          </label>
          <label>
            Task (optional)
            <input
              type="text"
              value={taskText}
              disabled={busy}
              placeholder="Optional engineering task"
              onChange={(event) => setTaskText(event.target.value)}
            />
          </label>
          <button
            type="button"
            className="btn-primary"
            disabled={busy}
            onClick={() => void handleGenerate()}
          >
            {busy ? "Working…" : "Generate"}
          </button>
        </div>
        {error ? <p className="error error-soft">{error}</p> : null}

        <div className="prompt-modal-body">
          {active ? (
            <div className="prompt-artifact">
              <div className="prompt-artifact-meta">
                <code>{active.prompt_key}</code>
                <span className="meta">baseline {active.baseline_version}</span>
                <span className="meta">{active.prompt_mode}</span>
                <span
                  className={`freshness-badge ${active.freshness.toLowerCase()}`}
                >
                  {active.freshness}
                </span>
                <button
                  type="button"
                  className="btn-secondary"
                  onClick={() => void handleCopy()}
                >
                  Copy
                </button>
              </div>
              <pre className="prompt-content">{active.content}</pre>
            </div>
          ) : (
            <p className="meta">
              Generate a prompt to view Markdown and copy it for a downstream
              agent.
            </p>
          )}

          {history.length > 0 ? (
            <div className="prompt-history">
              <h4>Recent history</h4>
              <ul>
                {history.map((item) => (
                  <li key={item.prompt_key}>
                    <button
                      type="button"
                      className="linkish"
                      onClick={() => void handleSelect(item.prompt_key)}
                    >
                      {item.prompt_key}
                    </button>{" "}
                    <span className="meta">
                      {item.baseline_version} · {item.prompt_mode}
                    </span>{" "}
                    <span
                      className={`freshness-badge ${item.freshness.toLowerCase()}`}
                    >
                      {item.freshness}
                    </span>
                  </li>
                ))}
              </ul>
            </div>
          ) : null}
        </div>
      </div>
    </div>,
    document.body,
  );
}
