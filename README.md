# System Intent PoC

**A runnable demonstration of controlled engineering agents:** multimodal artifacts are interpreted at the boundary; structured System Intent stays at the center; humans gate every baseline change.

Research prototype / proof of concept — not a production product.

[![License](https://img.shields.io/badge/License-Apache_2.0-blue.svg)](LICENSE)

![System Intent PoC — change proposal awaiting human review](docs/images/hero-proposal.png)

## Demo


https://github.com/user-attachments/assets/31a3d71b-0d08-4a2e-a1da-e9e3ed0f24fe



- **Video:** TODO(editor): add YouTube/Vimeo (or GitHub Release) link for the demo recording. Prefer a short clip in **Fixture** mode (no API key).
- More screenshots: [graph baseline](docs/images/graph-baseline.png) · [pipeline](docs/images/pipeline-and-settings.png)

## Try it

Docker and Docker Compose only:

```bash
docker compose up --build
```

Open **http://localhost:8080**. Start in **Fixture** mode (default) — no external AI key required.

Rebuild after frontend or dependency changes: `docker compose up --build`. Reset persisted state: `docker compose down -v`.

### Expected demo path

1. Leave mode on **Fixture**.
2. Select **Enterprise document-size note** → **Interpret & propose**.
3. Review the change proposal (impacts / validation) → **Accept into baseline**.
4. Inspect the System Intent graph for highlighted impact.
5. Optional: try **External Model-B diagram** (image) or **Standup / process note** (control: no structural change).

**Live AI** is optional: configure provider and API key under **AI settings**, or set env vars from [`.env.example`](.env.example). Do not expose port 8080 on the public internet with a real key (see [SECURITY.md](SECURITY.md)).

## See also

| | |
| --- | --- |
| **OSIS specification site** | https://open-system-intent-specification.fragrant-night-b3e2.workers.dev/ |
| **OSIS-RFC (draft standard)** | https://github.com/arvind-subramanian/OSIS-RFC |
| **This PoC** | https://github.com/arvind-subramanian/system-intent-poc |
| **Article** | TODO(editor): Substack URL |
| **Author** | [LinkedIn](https://www.linkedin.com/in/arvindsubramanian28/) |

This repository is an **accompanying demonstration**. It is not the Open System Intent Specification itself; see OSIS-RFC and the site above for the draft standard.

## What this proves / what it does not claim

**Shows**

- Interpretation at the boundary (Fixture or Live AI) producing observations and typed change ops
- Deterministic impact analysis, semantic validation, and human Accept/Reject before baseline mutation
- A browsable System Intent graph (goals → intent → design → system → proof)
- Optional prompt generation after Accept (CURRENT_STATE / DELTA_UPDATE)

**Does not claim**

- Production readiness, multi-tenant security, or authenticated principals
- An independent implementation of OSIS, measured product benefit, or certification
- That Live AI interpretation is sound without human review

## How it works

1. **Interpret** — text or image artifact → observations + proposed ops (fixture or model)
2. **Validate** — semantic checks against the CURRENT baseline
3. **Human gate** — Accept or Reject; baseline unchanged until Accept
4. **Mutate** — accepted ops update System Intent; optional prompt build for agents

## Walkthrough scenarios

| Scenario | What to expect |
| --- | --- |
| Enterprise document-size note | Assumption change; latency/cost/evidence impacts; Accept updates baseline |
| External Model-B diagram | Architecture / residency story against confidential-document constraints |
| Standup / process note | Control: observation only, no structural change proposal |

## Tests

```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
pytest
```

Tests use Fixture mode; live provider calls are mocked.

API reference: [docs/api.md](docs/api.md).

## License

Copyright 2026 Arvind Subramanian

Licensed under the Apache License, Version 2.0. See [LICENSE](LICENSE).
