export type DemoModality = "text" | "image";

export type DemoScenario = {
  id: string;
  modality: DemoModality;
  title: string;
  /** Short showcase blurb: what this seed proves / what to expect */
  scenario: string;
  /** Shown in the read-only / seeded artifact preview */
  preview: string;
  /** Text body submitted for text scenarios */
  text?: string;
  /** Public URL for curated image demos */
  imageUrl?: string;
  /** Exact filename required by fixture matcher */
  imageFilename?: string;
};

export const DEMO_SCENARIOS: DemoScenario[] = [
  {
    id: "s1-docsize",
    modality: "text",
    title: "Enterprise document-size note",
    scenario:
      "Enterprise workload changes assumption A-DOCSIZE-01 (max pages). Expect grounded claims plus latency, cost, and evidence impacts on System Intent.",
    preview:
      "We are onboarding enterprise customers whose documents can contain up to 100 pages.",
    text: "We are onboarding enterprise customers whose documents can contain up to 100 pages.",
  },
  {
    id: "s2-architecture",
    modality: "image",
    title: "External Model-B diagram",
    scenario:
      "Architecture diagram introduces external Model-B with residency risk. Expect CREATE/SUPERSEDE ops and a validation story against data-residency constraints.",
    preview: "architecture_external_model.png — Model Router → External Model-B (US)",
    imageUrl: "/demos/architecture_external_model.png",
    imageFilename: "architecture_external_model.png",
  },
  {
    id: "s3-no-change",
    modality: "text",
    title: "Standup / process note",
    scenario:
      "Control run: process notes with no semantic change to document size or architecture. Expect an observation only—no typed change proposal.",
    preview:
      "Standup notes: no change to document size assumptions or architecture. Discussed sprint capacity only.",
    text: "Standup notes: no change to document size assumptions or architecture. Discussed sprint capacity only.",
  },
];

export const DEFAULT_DEMO_ID = DEMO_SCENARIOS[0].id;

export function getDemoScenario(id: string): DemoScenario {
  return DEMO_SCENARIOS.find((s) => s.id === id) ?? DEMO_SCENARIOS[0];
}

/** Optimistic stages shown while the interpret request is in flight. */
export const PIPELINE_SKELETON = [
  {
    id: "persist",
    actor: "system" as const,
    title: "Persist engineering artifact",
    detail: "Storing artifact…",
    status: "running" as const,
  },
  {
    id: "interpret",
    actor: "interpreter" as const,
    title: "Interpret artifact",
    detail: "Waiting for interpreter (fixture or live AI)…",
    status: "pending" as const,
  },
  {
    id: "validate",
    actor: "system" as const,
    title: "Semantic validation",
    detail: "Pending…",
    status: "pending" as const,
  },
  {
    id: "impact",
    actor: "system" as const,
    title: "Deterministic impact analysis",
    detail: "Pending…",
    status: "pending" as const,
  },
  {
    id: "validation_rules",
    actor: "system" as const,
    title: "Deterministic validation rules",
    detail: "Pending…",
    status: "pending" as const,
  },
  {
    id: "human",
    actor: "human" as const,
    title: "Human decision gate",
    detail: "Pending…",
    status: "pending" as const,
  },
];

export async function fetchDemoImageFile(scenario: DemoScenario): Promise<File> {
  if (!scenario.imageUrl || !scenario.imageFilename) {
    throw new Error("Demo scenario is not an image artifact");
  }
  const response = await fetch(scenario.imageUrl);
  if (!response.ok) {
    throw new Error(`Failed to load demo image (${response.status})`);
  }
  const blob = await response.blob();
  return new File([blob], scenario.imageFilename, {
    type: blob.type || "image/png",
  });
}
