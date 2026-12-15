## Problem

Engineering intent is scattered across heterogeneous artifacts—requirements, conversations, architecture diagrams, decisions, tests, and runtime evidence. As systems evolve, new information must be reconciled with prior intent: what changed, what is affected, which decisions remain valid, and what must be reverified.

Current AI systems can interpret individual artifacts, but they typically reconstruct system meaning from context each time rather than operating against a persistent, authoritative model of intent.

## PoC thesis

This PoC explores whether a machine-operable **System Intent** model can serve as the semantic substrate for controlled engineering agents—so multimodal interpretation happens at the boundary, structured intent stays at the center, and humans alone commit accepted changes into the next baseline.

## What the demo loop shows

- Load a curated engineering **artifact** (text or image) against the current System Intent baseline.
- **Interpret** it: derive an observation and proposed semantic meaning (fixture or Live AI).
- Review a **change proposal**—typed operations, not a free-form rewrite of authoritative state.
- Inspect **deterministic impacts** and validation rules computed by the system from the graph.
- **Accept** to commit into a new CURRENT baseline, or Reject to leave baseline unchanged.
- Optionally open **Prompts** to inspect how element- and system-scoped prompt context is built from System Intent.

Source: `problem_statement/problem.md`
