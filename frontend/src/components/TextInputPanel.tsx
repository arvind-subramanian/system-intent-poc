import { useState, type FormEvent } from "react";

const SCENARIO_1_DEFAULT =
  "We are onboarding enterprise customers whose documents can contain up to 100 pages.";

type Props = {
  disabled?: boolean;
  onSubmit: (text: string) => Promise<void>;
};

export default function TextInputPanel({ disabled, onSubmit }: Props) {
  const [text, setText] = useState(SCENARIO_1_DEFAULT);
  const [busy, setBusy] = useState(false);

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    try {
      await onSubmit(text);
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="panel inputs-pane">
      <h2>Engineering artifacts</h2>
      <p className="panel-lead">
        Multimodal inputs (text or image) against the current System Intent baseline.
      </p>
      <form onSubmit={handleSubmit}>
        <label htmlFor="engineering-note">Text artifact</label>
        <textarea
          id="engineering-note"
          value={text}
          onChange={(event) => setText(event.target.value)}
          rows={8}
          disabled={disabled || busy}
        />
        <button
          type="submit"
          className="btn-primary"
          disabled={disabled || busy || !text.trim()}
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
