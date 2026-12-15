export type Baseline = {
  version: string;
  status: string;
  created_at: string;
};

export type IntentEntity = {
  entity_key: string;
  entity_type: string;
  title: string;
  canonical_text: string;
  attributes: Record<string, unknown>;
  status: string;
};

export type IntentRelation = {
  relation_key: string;
  relation_type: string;
  source_entity_key: string;
  target_entity_key: string;
  rationale: string | null;
};

export type IntentGraph = {
  baseline: Baseline;
  entities: IntentEntity[];
  relations: IntentRelation[];
};

export type EntityDetail = {
  baseline: Baseline;
  entity: IntentEntity;
  relations: IntentRelation[];
};

export type Observation = {
  id: number;
  observation_type: string;
  summary: string;
  structured_payload: Record<string, unknown>;
  confidence: number;
  created_at: string;
};

export type ChangeOperation = {
  id: number;
  sequence: number;
  operation_type: string;
  origin: string;
  target_entity_key: string | null;
  payload: Record<string, unknown>;
  rationale: string | null;
};

export type Impact = {
  id: number;
  source_entity_key: string;
  affected_entity_key: string;
  impact_type: string;
  reasoning_path: string[];
  explanation: string;
  deterministic: boolean;
};

export type Validation = {
  id: number;
  rule_id: string;
  code: string;
  outcome: string;
  severity: string;
  message: string;
  affected_entity_keys: string[];
  deterministic?: boolean;
};

export type Proposal = {
  id: number;
  baseline_id: number;
  summary: string;
  status: string;
  rationale: string | null;
  created_at: string;
  operations: ChangeOperation[];
  observation: Observation;
  impacts: Impact[];
  validations: Validation[];
};

export type Uncertainty = {
  summary: string;
};

export type PipelineStep = {
  id: string;
  actor: "system" | "interpreter" | "human" | string;
  title: string;
  detail: string;
  status: "done" | "blocked" | "awaiting" | "running" | "pending" | string;
};

export type GroundingClaim = {
  kind: string;
  entity_key: string | null;
  entity_type: string | null;
  field: string | null;
  old_value: unknown;
  new_value: unknown;
  summary: string;
};

export type InterpretResponse = {
  artifact: {
    id: number;
    modality: string;
    filename: string;
    mime_type: string;
    storage_path: string;
    created_at: string;
  };
  observations: Observation[];
  proposal: Proposal | null;
  uncertainties: Uncertainty[];
  interpretation_mode: string;
  interpretation_source: string;
  pipeline_trace: PipelineStep[];
  structured_grounding: GroundingClaim[];
};

export type DecisionResponse = {
  proposal: Proposal;
  decision: {
    id: number;
    proposal_id: number;
    decision: string;
    comment: string | null;
    created_at: string;
  };
  baseline: Baseline | null;
};

export type InterpretationMode = "fixture" | "live";

export type InterpretationProvider = "openai" | "openrouter" | "custom";

export type InterpretationConfig = {
  provider: InterpretationProvider;
  model: string;
  base_url: string;
  timeout_seconds: number;
  api_key_configured: boolean;
};

export type SaveInterpretationConfig = {
  provider: InterpretationProvider;
  model: string;
  base_url: string;
  timeout_seconds: number;
  api_key?: string;
};

const PROVIDER_DEFAULT_URLS: Record<InterpretationProvider, string> = {
  openai: "https://api.openai.com/v1",
  openrouter: "https://openrouter.ai/api/v1",
  custom: "",
};

export const PROVIDER_MODEL_PLACEHOLDERS: Record<InterpretationProvider, string> = {
  openai: "gpt-4o-mini",
  openrouter: "openai/gpt-4o-mini",
  custom: "model-name",
};

export function defaultBaseUrl(provider: InterpretationProvider): string {
  return PROVIDER_DEFAULT_URLS[provider];
}

export type InterpretFailureClaim = {
  entity_key: string | null;
  field: string | null;
  claimed_old: unknown;
  claimed_new: unknown;
  baseline_value: unknown;
};

export type InterpretFailureDetail = {
  code: string;
  title: string;
  detail: string;
  thesis: string;
  claim?: InterpretFailureClaim | null;
  next_step?: string | null;
  pipeline_trace?: PipelineStep[];
  structured_grounding?: GroundingClaim[];
  interpretation_mode?: string | null;
  interpretation_source?: string | null;
  observation_summaries?: string[];
};

export class InterpretFailure extends Error {
  readonly failure: InterpretFailureDetail;
  readonly status: number;

  constructor(failure: InterpretFailureDetail, status = 422) {
    super(failure.title || failure.detail);
    this.name = "InterpretFailure";
    this.failure = {
      ...failure,
      claim: failure.claim ?? null,
      next_step: failure.next_step ?? null,
      pipeline_trace: failure.pipeline_trace ?? [],
      structured_grounding: failure.structured_grounding ?? [],
      interpretation_mode: failure.interpretation_mode ?? null,
      interpretation_source: failure.interpretation_source ?? null,
      observation_summaries: failure.observation_summaries ?? [],
    };
    this.status = status;
  }
}

function isInterpretFailureDetail(value: unknown): value is InterpretFailureDetail {
  if (!value || typeof value !== "object") return false;
  const obj = value as Record<string, unknown>;
  return (
    typeof obj.code === "string" &&
    typeof obj.title === "string" &&
    typeof obj.detail === "string" &&
    typeof obj.thesis === "string"
  );
}

async function readErrorDetail(response: Response, fallback: string): Promise<string> {
  const text = await response.text();
  if (!text) return fallback;
  try {
    const parsed = JSON.parse(text) as { detail?: unknown };
    if (typeof parsed.detail === "string") return parsed.detail;
    if (isInterpretFailureDetail(parsed.detail)) return parsed.detail.title;
    if (Array.isArray(parsed.detail)) {
      return parsed.detail
        .map((item) =>
          typeof item === "string"
            ? item
            : typeof item === "object" && item && "msg" in item
              ? String((item as { msg: unknown }).msg)
              : JSON.stringify(item),
        )
        .join("; ");
    }
  } catch {
    // not JSON
  }
  return text;
}

async function throwInterpretError(
  response: Response,
  fallback: string,
): Promise<never> {
  const text = await response.text();
  if (text) {
    try {
      const parsed = JSON.parse(text) as { detail?: unknown };
      if (isInterpretFailureDetail(parsed.detail)) {
        throw new InterpretFailure(parsed.detail, response.status);
      }
      if (typeof parsed.detail === "string") {
        throw new Error(parsed.detail);
      }
      if (Array.isArray(parsed.detail)) {
        throw new Error(
          parsed.detail
            .map((item) =>
              typeof item === "string"
                ? item
                : typeof item === "object" && item && "msg" in item
                  ? String((item as { msg: unknown }).msg)
                  : JSON.stringify(item),
            )
            .join("; "),
        );
      }
    } catch (err) {
      if (err instanceof InterpretFailure) throw err;
      if (err instanceof Error && !(err instanceof SyntaxError)) throw err;
    }
  }
  throw new Error(text || fallback);
}

export async function fetchGraph(): Promise<IntentGraph> {
  const response = await fetch("/api/intent/graph");
  if (!response.ok) {
    throw new Error(`Failed to load graph (${response.status})`);
  }
  return response.json();
}

export async function fetchEntity(entityKey: string): Promise<EntityDetail> {
  const response = await fetch(`/api/intent/entities/${encodeURIComponent(entityKey)}`);
  if (!response.ok) {
    throw new Error(`Failed to load entity ${entityKey} (${response.status})`);
  }
  return response.json();
}

export async function fetchInterpretationMode(): Promise<InterpretationMode> {
  const response = await fetch("/api/interpretation/mode");
  if (!response.ok) {
    throw new Error(`Failed to load interpretation mode (${response.status})`);
  }
  const body = (await response.json()) as { mode: string };
  return body.mode === "live" ? "live" : "fixture";
}

export async function setInterpretationMode(
  mode: InterpretationMode,
): Promise<InterpretationMode> {
  const response = await fetch("/api/interpretation/mode", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ mode }),
  });
  if (!response.ok) {
    throw new Error(await readErrorDetail(response, `Failed to set mode (${response.status})`));
  }
  const body = (await response.json()) as { mode: string };
  return body.mode === "live" ? "live" : "fixture";
}

export async function fetchInterpretationConfig(): Promise<InterpretationConfig> {
  const response = await fetch("/api/interpretation/config");
  if (!response.ok) {
    throw new Error(`Failed to load interpretation config (${response.status})`);
  }
  return response.json();
}

export async function saveInterpretationConfig(
  config: SaveInterpretationConfig,
): Promise<InterpretationConfig> {
  const payload: Record<string, unknown> = {
    provider: config.provider,
    model: config.model,
    base_url: config.base_url,
    timeout_seconds: config.timeout_seconds,
  };
  if (config.api_key) {
    payload.api_key = config.api_key;
  }
  const response = await fetch("/api/interpretation/config", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!response.ok) {
    throw new Error(
      await readErrorDetail(response, `Failed to save config (${response.status})`),
    );
  }
  return response.json();
}

export async function submitText(text: string): Promise<InterpretResponse> {
  const response = await fetch("/api/inputs/text", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ text, filename: "scenario1.txt" }),
  });
  if (!response.ok) {
    await throwInterpretError(response, `Submit failed (${response.status})`);
  }
  return response.json();
}

export async function submitImage(file: File): Promise<InterpretResponse> {
  const form = new FormData();
  form.append("file", file);
  const response = await fetch("/api/inputs/image", {
    method: "POST",
    body: form,
  });
  if (!response.ok) {
    await throwInterpretError(
      response,
      `Image submit failed (${response.status})`,
    );
  }
  return response.json();
}

export async function fetchAwaitingProposals(): Promise<Proposal[]> {
  const response = await fetch("/api/proposals?status=AWAITING_REVIEW");
  if (!response.ok) {
    throw new Error(`Failed to load proposals (${response.status})`);
  }
  return response.json();
}

export async function decideProposal(
  proposalId: number,
  decision: "ACCEPT" | "REJECT",
  comment?: string,
): Promise<DecisionResponse> {
  const response = await fetch(`/api/proposals/${proposalId}/decision`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ decision, comment }),
  });
  if (!response.ok) {
    throw new Error(
      await readErrorDetail(response, `Decision failed (${response.status})`),
    );
  }
  return response.json();
}

export type PromptScopeType = "SYSTEM" | "SYSTEM_ELEMENT";
export type PromptMode = "CURRENT_STATE" | "DELTA_UPDATE";

export type PromptListItem = {
  prompt_key: string;
  baseline_version: string;
  scope_type: PromptScopeType;
  scope_entity_key: string | null;
  prompt_mode: PromptMode;
  freshness: "CURRENT" | "REUSABLE" | "STALE";
  created_at: string;
};

export type PromptArtifact = {
  prompt_key: string;
  baseline_version: string;
  scope_type: PromptScopeType;
  scope_entity_key: string | null;
  prompt_mode: PromptMode;
  task_text: string | null;
  template_version: string;
  builder_version: string;
  content: string;
  content_hash: string;
  freshness: "CURRENT" | "REUSABLE" | "STALE";
  supersedes_prompt_id: number | null;
  created_at: string;
  sources: {
    source_type: string;
    source_key: string;
    source_fingerprint: string;
  }[];
};

export async function buildPrompt(payload: {
  scope_type: PromptScopeType;
  scope_entity_key?: string | null;
  prompt_mode: PromptMode;
  task_text?: string | null;
}): Promise<PromptArtifact> {
  const response = await fetch("/api/prompts/build", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!response.ok) {
    throw new Error(
      await readErrorDetail(response, `Prompt build failed (${response.status})`),
    );
  }
  return response.json();
}

export async function listPrompts(params?: {
  scope_type?: PromptScopeType;
  scope_entity_key?: string;
  prompt_mode?: PromptMode;
}): Promise<PromptListItem[]> {
  const query = new URLSearchParams();
  if (params?.scope_type) query.set("scope_type", params.scope_type);
  if (params?.scope_entity_key) {
    query.set("scope_entity_key", params.scope_entity_key);
  }
  if (params?.prompt_mode) query.set("prompt_mode", params.prompt_mode);
  const suffix = query.toString() ? `?${query}` : "";
  const response = await fetch(`/api/prompts${suffix}`);
  if (!response.ok) {
    throw new Error(`Failed to list prompts (${response.status})`);
  }
  return response.json();
}

export async function fetchPrompt(promptKey: string): Promise<PromptArtifact> {
  const response = await fetch(`/api/prompts/${encodeURIComponent(promptKey)}`);
  if (!response.ok) {
    throw new Error(`Failed to load prompt (${response.status})`);
  }
  return response.json();
}
