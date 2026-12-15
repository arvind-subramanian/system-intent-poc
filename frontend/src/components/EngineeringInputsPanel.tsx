import { useEffect, useRef, useState, type FormEvent } from "react";

import {
  DEMO_SCENARIOS,
  DEFAULT_DEMO_ID,
  fetchDemoImageFile,
  getDemoScenario,
  type DemoScenario,
} from "../demoScenarios";

type Props = {
  disabled?: boolean;
  interpretationMode?: "fixture" | "live";
  onSubmitText: (text: string) => Promise<void>;
  onSubmitImage: (file: File) => Promise<void>;
};

export default function EngineeringInputsPanel({
  disabled,
  interpretationMode = "fixture",
  onSubmitText,
  onSubmitImage,
}: Props) {
  const isFixture = interpretationMode === "fixture";
  const [selectedId, setSelectedId] = useState(DEFAULT_DEMO_ID);
  const [text, setText] = useState(getDemoScenario(DEFAULT_DEMO_ID).text ?? "");
  const [busy, setBusy] = useState(false);
  const [liveFileName, setLiveFileName] = useState<string | null>(null);
  const fileRef = useRef<HTMLInputElement>(null);
  const prevMode = useRef(interpretationMode);

  const selected = getDemoScenario(selectedId);

  useEffect(() => {
    if (prevMode.current !== interpretationMode) {
      prevMode.current = interpretationMode;
      setSelectedId(DEFAULT_DEMO_ID);
      setText(getDemoScenario(DEFAULT_DEMO_ID).text ?? "");
      setLiveFileName(null);
      if (fileRef.current) fileRef.current.value = "";
    }
  }, [interpretationMode]);

  function selectScenario(scenario: DemoScenario) {
    setSelectedId(scenario.id);
    if (scenario.modality === "text") {
      setText(scenario.text ?? "");
      setLiveFileName(null);
      if (fileRef.current) fileRef.current.value = "";
    } else {
      setLiveFileName(scenario.imageFilename ?? null);
      if (fileRef.current) fileRef.current.value = "";
    }
  }

  async function handleObserve(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    try {
      if (isFixture) {
        if (selected.modality === "text") {
          await onSubmitText(selected.text ?? "");
        } else {
          await onSubmitImage(await fetchDemoImageFile(selected));
        }
        return;
      }

      if (selected.modality === "text") {
        if (!text.trim()) return;
        await onSubmitText(text);
        return;
      }

      const picked = fileRef.current?.files?.[0];
      if (picked) {
        await onSubmitImage(picked);
      } else {
        await onSubmitImage(await fetchDemoImageFile(selected));
      }
    } finally {
      setBusy(false);
    }
  }

  const canSubmit =
    isFixture ||
    (selected.modality === "text" ? Boolean(text.trim()) : true);

  return (
    <section className="panel inputs-pane">
      <h2>Engineering artifacts</h2>
      <p className="panel-lead thesis-line">
        Multimodal inputs (text or image) against the current System Intent baseline.
      </p>
      <p className="panel-lead">
        {isFixture
          ? "Fixture mode: curated artifacts are locked for a reproducible run. Seeds only — meaning and blast radius are computed after Interpret."
          : "Live mode: load a seed or edit / upload your own. AI grounds meaning; the system still owns impacts."}
      </p>

      <p className="modality-callout meta">
        Text and image supported · audio/video later
      </p>

      <div className="demo-scenario-list" role="listbox" aria-label="Demo artifact seeds">
        {DEMO_SCENARIOS.map((scenario) => {
          const active = scenario.id === selectedId;
          return (
            <button
              key={scenario.id}
              type="button"
              role="option"
              aria-selected={active}
              className={`demo-scenario-card ${active ? "active" : ""}`}
              disabled={disabled || busy}
              onClick={() => selectScenario(scenario)}
            >
              <span className={`demo-modality ${scenario.modality}`}>
                {scenario.modality === "text" ? "TEXT" : "IMAGE"}
              </span>
              <strong>{scenario.title}</strong>
            </button>
          );
        })}
      </div>

      <div className="demo-scenario-blurb">
        <span className="meta">Scenario</span>
        <p>{selected.scenario}</p>
      </div>

      <form onSubmit={handleObserve}>
        {isFixture ? (
          <div className="artifact-preview">
            <label>Selected artifact</label>
            {selected.modality === "text" ? (
              <pre className="artifact-preview-body">{selected.preview}</pre>
            ) : (
              <div className="artifact-preview-image">
                <img
                  src={selected.imageUrl}
                  alt={selected.imageFilename ?? "Architecture diagram"}
                />
                <code>{selected.imageFilename}</code>
              </div>
            )}
          </div>
        ) : selected.modality === "text" ? (
          <div className="artifact-preview artifact-editor">
            <label htmlFor="engineering-note">Text artifact</label>
            <textarea
              id="engineering-note"
              value={text}
              onChange={(event) => setText(event.target.value)}
              rows={7}
              disabled={disabled || busy}
            />
          </div>
        ) : (
          <div className="artifact-preview artifact-editor">
            <label htmlFor="engineering-image">Image artifact</label>
            <div className="artifact-preview-image seeded">
              <img
                src={selected.imageUrl}
                alt={selected.imageFilename ?? "Architecture diagram"}
              />
              <code>{liveFileName ?? selected.imageFilename}</code>
            </div>
            <input
              id="engineering-image"
              ref={fileRef}
              type="file"
              accept="image/*"
              disabled={disabled || busy}
              onChange={(event) => {
                const file = event.target.files?.[0];
                setLiveFileName(file?.name ?? selected.imageFilename ?? null);
              }}
            />
          </div>
        )}

        <button
          type="submit"
          className="btn-primary"
          disabled={disabled || busy || !canSubmit}
        >
          {busy ? "Interpreting…" : "Interpret & propose"}
        </button>
        <p className="cta-helper">
          Runs interpretation, then shows a change proposal and highlights impact on
          System Intent. Baseline stays unchanged until you Accept.
        </p>
      </form>
    </section>
  );
}
