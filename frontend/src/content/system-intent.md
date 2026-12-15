## What System Intent is

System Intent is a **persistent, authoritative, typed model** of what the system is meant to be. It runs left to right as layers: **Goals → Intent (requirements, constraints, assumptions) → Design → System → Proof**.

It is not a chat transcript, not a document store, and not an infrastructure topology graph. It is the semantic substrate agents interpret *against*, and humans commit *into*.

## Architectural loop

```text
Engineering artifact (text / image)
        → Interpreter (fixture or Live AI)
        → Semantic validation against CURRENT
        → Change proposal + impact overlays  (if validation passes)
        → Human Accept / Reject
        → New CURRENT baseline  (Accept only)
```

Thesis: multimodal interpretation at the boundary, structured semantic intent at the center, controlled agentic change, deterministic validation underneath.

**Overlays and proposals are analysis. Only Accept mutates CURRENT.**

## Change proposal as an aggregate

A **Change proposal** is not a single blob of AI prose. It is a **composed record** of several entity kinds, each with a clear authority. The right-hand pane and pipeline surface these parts; Impact diff marks related nodes on System Intent.

| Part | What it holds | Authority |
|------|----------------|-----------|
| **Observation** | What was seen in the artifact (summary, type, confidence, source file) | **Interpreter** (fixture or Live AI) |
| **Structured grounding** | Entity-grounded claims of *meaning* (e.g. `A-DOCSIZE-01.max_pages: 10 → 100`) — not blast radius | **Interpreter** |
| **Uncertainties** | Gaps or ambiguity the interpreter flagged | **Interpreter** |
| **Semantic operations** | Claimed typed mutations (`UPDATE_ENTITY`, `CREATE_ENTITY`, `CREATE_RELATION`, `SUPERSEDE_ENTITY`, …) including claimed old → new | **Interpreter** |
| **Semantic validation** | Old-value / target consistency against CURRENT before a proposal is built | **Deterministic system** — can **block** with no proposal |
| **Deterministic impacts** | Blast radius via graph closure (requirements, constraints, design, evidence) | **Deterministic system** |
| **Deterministic validations** | Rule checks on the proposal (e.g. data residency) | **Deterministic system** |
| **Deterministic operations** | System-authored follow-ons (e.g. mark evidence stale) | **Deterministic system** |
| **Human decision** | Accept into a new baseline, or Reject | **Human** — only Accept commits |

### Interpreter vs system vs human

- **Interpreter** proposes meaning and candidate semantic ops. It is **not** trusted on current baseline state and does **not** choose blast radius.
- **System** checks claims against CURRENT, closes the graph for impacts, runs deterministic rules, and may add deterministic ops.
- **Human** is the normative gate. Reject leaves CURRENT unchanged; Accept creates a new CURRENT version.

### Origins on operations

Within a proposal, operations carry provenance:

- `AGENT_INTERPRETATION` — from the interpreter’s drafts  
- `DETERMINISTIC_RULE` — authored by the system (e.g. stale evidence)

## Blocked path vs proposal path

**Semantic validation** runs *before* impact analysis:

1. If claimed `old` ≠ CURRENT (or targets are invalid), the run **blocks**. You get a validation-gate narrative (claimed vs baseline, thesis, next step). **No Change proposal**, no impact overlays, no Accept.
2. If validation passes, the system builds the **Change proposal** aggregate (ops, impacts, validations) and paints Impact diff on System Intent.

That split is intentional: stale or invented “current state” must not silently rewrite System Intent.

## Reading this UI

| Region | Role |
|--------|------|
| **Left — Engineering artifacts** | Multimodal inputs against CURRENT |
| **Center — System Intent** | Authoritative baseline; Change extent + Impact diff when a proposal awaits review |
| **Pipeline** | Who ran which stage (interpreter / system / human) |
| **Right — Change proposal** | Decision brief, blockers, expandable aggregate; Accept / Reject |

Impact diff marks: **solid** = operated · **dashed** = derived impact · **red** = validation fail.

## PoC scope

This is **Slice 3.5** — a vertical slice proving the substrate thesis, not a full PLM, requirements tool, or production agent platform.

For deeper specification see the repo paths `problem_statement/problem.md` and `spec/masterspec.md`.
