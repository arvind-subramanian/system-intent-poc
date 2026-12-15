import { useEffect, useRef, useState, type FormEvent } from "react";

import {
  defaultBaseUrl,
  fetchInterpretationConfig,
  PROVIDER_MODEL_PLACEHOLDERS,
  saveInterpretationConfig,
  type InterpretationConfig,
  type InterpretationMode,
  type InterpretationProvider,
} from "../api";

type Props = {
  mode: InterpretationMode;
  disabled?: boolean;
  onSaved?: (config: InterpretationConfig) => void;
  onError?: (message: string) => void;
};

export default function InterpretationSettingsPanel({
  mode,
  disabled,
  onSaved,
  onError,
}: Props) {
  const isLive = mode === "live";
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [apiKeyConfigured, setApiKeyConfigured] = useState(false);
  const [provider, setProvider] = useState<InterpretationProvider>("openai");
  const [model, setModel] = useState("gpt-4o-mini");
  const [baseUrl, setBaseUrl] = useState(defaultBaseUrl("openai"));
  const [timeoutSeconds, setTimeoutSeconds] = useState(60);
  const [apiKey, setApiKey] = useState("");
  const [savedHint, setSavedHint] = useState<string | null>(null);
  const hostRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const config = await fetchInterpretationConfig();
        if (cancelled) return;
        setProvider(config.provider);
        setModel(config.model);
        setBaseUrl(config.base_url);
        setTimeoutSeconds(config.timeout_seconds);
        setApiKeyConfigured(config.api_key_configured);
      } catch (err) {
        if (!cancelled) {
          onError?.(err instanceof Error ? err.message : "Failed to load config");
        }
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [onError]);

  useEffect(() => {
    if (!isLive) setOpen(false);
  }, [isLive]);

  useEffect(() => {
    if (!open) return;

    function onPointerDown(event: MouseEvent) {
      const host = hostRef.current;
      if (!host || host.contains(event.target as Node)) return;
      setOpen(false);
    }

    function onKey(event: KeyboardEvent) {
      if (event.key === "Escape") setOpen(false);
    }

    document.addEventListener("mousedown", onPointerDown);
    window.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("mousedown", onPointerDown);
      window.removeEventListener("keydown", onKey);
    };
  }, [open]);

  function handleProviderChange(next: InterpretationProvider) {
    setProvider(next);
    if (next !== "custom") {
      setBaseUrl(defaultBaseUrl(next));
    }
  }

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setSavedHint(null);
    try {
      const saved = await saveInterpretationConfig({
        provider,
        model,
        base_url: baseUrl,
        timeout_seconds: timeoutSeconds,
        api_key: apiKey.trim() || undefined,
      });
      setApiKeyConfigured(saved.api_key_configured);
      setApiKey("");
      setSavedHint("Settings saved");
      onSaved?.(saved);
    } catch (err) {
      onError?.(err instanceof Error ? err.message : "Failed to save settings");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="interpretation-settings" ref={hostRef}>
      <button
        type="button"
        className="settings-toggle btn-secondary"
        aria-expanded={open}
        aria-haspopup="dialog"
        title={
          isLive
            ? "Live AI settings"
            : "Switch to Live AI to configure"
        }
        disabled={disabled || !isLive}
        onClick={() => setOpen((value) => !value)}
      >
        AI settings
      </button>
      {open && isLive ? (
        <form
          className="settings-popover"
          onSubmit={handleSubmit}
          role="dialog"
          aria-label="Live AI settings"
        >
          <div className="settings-popover-grid">
            <label>
              Provider
              <select
                value={provider}
                disabled={disabled || busy}
                onChange={(event) =>
                  handleProviderChange(event.target.value as InterpretationProvider)
                }
              >
                <option value="openai">OpenAI</option>
                <option value="openrouter">OpenRouter</option>
                <option value="custom">Custom</option>
              </select>
            </label>
            <label>
              Model
              <input
                type="text"
                value={model}
                placeholder={PROVIDER_MODEL_PLACEHOLDERS[provider]}
                disabled={disabled || busy}
                onChange={(event) => setModel(event.target.value)}
              />
            </label>
          </div>
          <label>
            Base URL
            <input
              type="url"
              value={baseUrl}
              disabled={disabled || busy || provider !== "custom"}
              onChange={(event) => setBaseUrl(event.target.value)}
            />
          </label>
          <label>
            API key
            <input
              type="password"
              value={apiKey}
              autoComplete="off"
              placeholder={
                apiKeyConfigured ? "Leave blank to keep current key" : "sk-..."
              }
              disabled={disabled || busy}
              onChange={(event) => setApiKey(event.target.value)}
            />
            {apiKeyConfigured ? (
              <span className="configured-badge">Configured</span>
            ) : null}
          </label>
          <label>
            Timeout (seconds)
            <input
              type="number"
              min={5}
              max={300}
              value={timeoutSeconds}
              disabled={disabled || busy}
              onChange={(event) => setTimeoutSeconds(Number(event.target.value))}
            />
          </label>
          <div className="settings-popover-actions">
            <button
              type="submit"
              className="btn-primary"
              disabled={disabled || busy}
            >
              {busy ? "Saving…" : "Save settings"}
            </button>
            {savedHint ? <span className="meta saved-hint">{savedHint}</span> : null}
          </div>
        </form>
      ) : null}
    </div>
  );
}
