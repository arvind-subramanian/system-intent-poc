# System Intent — Research Prototype

**Separating the interpretation of engineering artefacts from the authority to change a system's intended definition.**

[![License: Apache 2.0](https://img.shields.io/badge/License-Apache_2.0-blue.svg)](LICENSE)

AI agents can interpret engineering artefacts, but interpretation does not confer authority to change requirements, assumptions or architectural decisions.

This prototype maintains **System Intent as an explicit, structured, machine-operable baseline** against which proposed engineering changes can be analysed, validated and reviewed. The accepted baseline can also serve as a source of context for downstream engineering agents.

The prototype accompanies the [Open System Intent Specification (OSIS)](https://github.com/arvind-subramanian/OSIS-RFC), a proposed open specification. It is a runnable research prototype.

![System Intent graph and a change proposal awaiting human review](docs/images/hero-proposal.png)

## Demo

https://github.com/user-attachments/assets/31a3d71b-0d08-4a2e-a1da-e9e3ed0f24fe

The demonstration uses an enterprise document-processing system to explore how changes to assumptions and architectural decisions affect related requirements, constraints and verification evidence.

## Why System Intent?

Consider a document-processing system designed around an assumption about input document size. A new enterprise requirement changes that assumption. The implications may extend beyond the input-processing component to latency requirements, operating cost and the applicability of existing evaluation evidence.

Context discovery can retrieve existing decisions and constraints, but does not by itself confer authority on a newly interpreted statement. System Intent explicitly represents engineering knowledge that has a governing role in system evolution. It complements context discovery, retrieval and agent memory rather than replacing them.

## Architectural approach

```mermaid
flowchart TD
    A["Engineering artefacts<br/>Text and images"] --> I["Interpretation<br/>Fixture / Live AI"]
    I --> P["Observations and proposed operations"]
    P -->|Observation only| O["No structural change proposed"]
    P -->|Change proposed| V["Impact analysis and semantic validation"]
    B["CURRENT System Intent baseline"] --> V
    V --> H{"Human review"}
    H -->|Reject| R["Baseline unchanged"]
    H -->|Accept| M["Apply accepted operations"]
    M --> N["Updated System Intent baseline"]
    N --> G["Optional derived agent prompts<br/>CURRENT_STATE / DELTA_UPDATE"]
```

The central distinction is between three responsibilities:

| Responsibility | Role in the prototype |
| --- | --- |
| Interpretation | Convert incoming artefacts into observations and typed proposed operations. Interpretation does not itself modify the baseline. |
| Change analysis and governance | Analyse affected elements, evaluate proposed operations against implemented semantic rules, and present the proposal for human acceptance or rejection. |
| Authoritative engineering state | Maintain the accepted System Intent baseline and optionally derive prompts for downstream agents. |

The baseline is represented as a graph organised into five layers: **Goals → Intent → Design → System → Proof**. Relationships between elements provide the basis for impact analysis and for relating engineering decisions to requirements, constraints and evidence.

Impact analysis is deterministic with respect to the represented relationships and implemented rules. This does not establish that the graph captures every real-world dependency or that its conclusions are complete.

Human acceptance authorises a baseline change; it does not establish that the resulting design or implementation has been independently verified. The Proof layer represents verification evidence and its relationships, rather than constituting a formal proof of system correctness.

## Quick start

**Prerequisites:** Git, Docker and Docker Compose.

```bash
git clone https://github.com/arvind-subramanian/system-intent-poc.git
cd system-intent-poc
docker compose up --build
```

Open **<http://localhost:8080>**.

Start in **Fixture** mode (the default). No external AI provider or API key is required. Fixture mode allows the structured change-processing workflow to be explored independently of live model interpretation.

### Walkthrough

1. Inspect the current System Intent graph.
2. Select **Enterprise document-size note** and click **Interpret & propose**.
3. Review the observations, proposed changes, impact analysis and validation results.
4. Select **Accept into baseline** and inspect the resulting graph and highlighted impact.
5. Explore the other scenarios below. Use **Reject** on a proposed change to observe the alternative path in which the baseline remains unchanged.

To rebuild after frontend or dependency changes:

```bash
docker compose up --build
```

To reset persisted application state:

```bash
docker compose down -v
docker compose up --build
```

**Warning:** `docker compose down -v` removes Compose-managed volumes and their persisted data.

## Walkthrough scenarios

| Scenario | Engineering question | Expected behaviour |
| --- | --- | --- |
| Enterprise document-size note | What else is affected when an operational assumption changes? | Proposes an assumption change and identifies related latency, cost and evidence impacts. Acceptance updates the baseline. |
| External Model-B diagram | How should an externally proposed architecture be considered against existing constraints? | Interprets an image and explores architecture and residency implications in the context of confidential-document constraints. |
| Standup / process note | Should every incoming artefact result in an engineering change? | Produces an observation without a structural change proposal. Acts as a control scenario. |

The third scenario is intentional: interpreting new information need not imply modifying the system's intended definition.

## Live AI interpretation

Live AI is optional. Configure the provider and API key under **AI settings**, or use the environment variables documented in [`.env.example`](.env.example).

Do not submit sensitive engineering artefacts to an external provider without appropriate authorisation. This prototype is intended for local experimentation and does not provide authenticated principals or multi-tenant security. Do not expose it to untrusted networks, particularly when using a real API key. See [SECURITY.md](SECURITY.md).

## What this prototype demonstrates

- Multimodal interpretation at a defined boundary, producing structured observations and typed change proposals.
- Deterministic impact analysis and semantic validation against a represented engineering baseline.
- Explicit human acceptance or rejection before proposed changes become part of that baseline.
- A browsable graph connecting goals, intent, design, system elements and verification evidence.
- Optional generation of `CURRENT_STATE` and `DELTA_UPDATE` prompts after acceptance.

### Scope and limitations

This repository does not establish:

- The accuracy or soundness of general-purpose AI interpretation of engineering artefacts.
- The completeness of impact analysis or the correctness of the represented system.
- End-to-end enforcement of System Intent by downstream coding or engineering agents. Prompt generation is not implementation verification.
- Measured improvements in engineering productivity, reliability or integration outcomes.
- Production readiness, specification conformance or independent implementation of OSIS.

## Tests

```bash
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pytest
```

Tests use Fixture mode; live provider calls are mocked. They do not establish the reliability of live model outputs.

API reference: [docs/api.md](docs/api.md).

## Relationship to OSIS

The Open System Intent Specification and this repository serve different purposes. OSIS describes a proposed representation and semantics for System Intent. This prototype explores the behaviour of selected concepts in a concrete engineering workflow. Neither the prototype's data model nor its implementation should be treated as the normative definition of OSIS.

- [Open System Intent Specification — documentation](https://open-system-intent-specification.fragrant-night-b3e2.workers.dev/)
- [OSIS-RFC — proposed specification repository](https://github.com/arvind-subramanian/OSIS-RFC)

## Author and license

Arvind Subramanian · [LinkedIn](https://www.linkedin.com/in/arvindsubramanian28/)

Copyright 2026 Arvind Subramanian.

Licensed under the Apache License, Version 2.0. See [LICENSE](LICENSE).
