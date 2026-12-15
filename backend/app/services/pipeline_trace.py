"""Build human-readable interpretation pipeline traces for the demo UI."""

from __future__ import annotations

from pydantic import BaseModel

from app.domain.enums import ImpactType, OperationOrigin
from app.services.grounding import GroundingClaim
from app.services.interpretation import InterpretationResult


class PipelineStep(BaseModel):
    id: str
    actor: str  # system | interpreter | human
    title: str
    detail: str
    status: str  # done | blocked | awaiting


def _itype(impact) -> str:
    value = getattr(impact, "impact_type", "")
    return value.value if hasattr(value, "value") else str(value)


def _origin(operation) -> str:
    value = getattr(operation, "origin", "")
    return value.value if hasattr(value, "value") else str(value)


def _interpreter_label(interpretation: InterpretationResult) -> str:
    source = interpretation.interpretation_source
    mode = interpretation.interpretation_mode
    if source == "FIXTURE" or mode == "fixture":
        return "FIXTURE"
    return "LIVE AI"


def _interpret_detail(
    interpretation: InterpretationResult,
    grounding: list[GroundingClaim] | None,
) -> str:
    actor = _interpreter_label(interpretation)
    lines = [f"{actor} extracted structured grounding (not blast radius)."]
    if grounding:
        for claim in grounding:
            lines.append(f"Grounded claim: {claim.summary}")
    else:
        lines.append("Grounded claim: none.")
    if interpretation.uncertainties and any(c.kind != "NONE" for c in (grounding or [])):
        lines.append(
            "Uncertainties: " + "; ".join(interpretation.uncertainties)
        )
    return "\n".join(lines)


def _bucket_impacts(
    impacts: list,
    entity_types: dict[str, str] | None,
) -> str:
    buckets: dict[str, list[str]] = {
        "Requirements": [],
        "Constraints": [],
        "Design": [],
        "Evidence": [],
        "Other": [],
    }
    type_map = entity_types or {}

    for impact in impacts:
        key = getattr(impact, "affected_entity_key", "")
        etype = type_map.get(key, "")
        label = f"{key} ({_itype(impact)})"
        if etype == "Requirement":
            buckets["Requirements"].append(label)
        elif etype == "Constraint":
            buckets["Constraints"].append(label)
        elif etype == "DesignDecision":
            buckets["Design"].append(label)
        elif etype in {"Evidence", "Verification"}:
            buckets["Evidence"].append(label)
        else:
            buckets["Other"].append(label)

    lines = [
        "System closed over System Intent edges (interpreter does not choose blast radius)."
    ]
    for name, items in buckets.items():
        if not items:
            continue
        lines.append(f"{name}: {', '.join(items)}")
    if len(lines) == 1:
        lines.append("No impacted entities recorded.")
    return "\n".join(lines)


def build_pipeline_trace(
    *,
    artifact_modality: str,
    artifact_filename: str,
    baseline_version: str,
    interpretation: InterpretationResult,
    proposal=None,
    observation_only: bool = False,
    blocked_detail: str | None = None,
    blocked_after: str | None = None,
    grounding: list[GroundingClaim] | None = None,
    entity_types: dict[str, str] | None = None,
) -> list[PipelineStep]:
    """Assemble pipeline steps grounded in the interpretation / proposal outcome."""
    steps: list[PipelineStep] = [
        PipelineStep(
            id="persist",
            actor="system",
            title="Persist engineering artifact",
            detail=(
                f"Stored {artifact_modality.lower()} artifact "
                f"‘{artifact_filename}’. Baseline {baseline_version} remains CURRENT."
            ),
            status="done",
        )
    ]

    if blocked_after == "persist" and blocked_detail:
        steps.append(
            PipelineStep(
                id="interpret",
                actor="interpreter",
                title="Interpret artifact",
                detail=blocked_detail,
                status="blocked",
            )
        )
        return steps

    steps.append(
        PipelineStep(
            id="interpret",
            actor="interpreter",
            title="Interpret artifact",
            detail=_interpret_detail(interpretation, grounding),
            status="done",
        )
    )

    if blocked_after == "interpret" and blocked_detail:
        steps.append(
            PipelineStep(
                id="validate",
                actor="system",
                title="Semantic validation",
                detail=blocked_detail,
                status="blocked",
            )
        )
        return steps

    if observation_only or not interpretation.operation_drafts:
        unc = interpretation.uncertainties
        unc_bit = (
            f" Uncertainties: {'; '.join(unc)}" if unc else " No semantic change proposed."
        )
        steps.extend(
            [
                PipelineStep(
                    id="validate",
                    actor="system",
                    title="Semantic validation",
                    detail="Skipped — no candidate operations to validate against baseline.",
                    status="done",
                ),
                PipelineStep(
                    id="impact",
                    actor="system",
                    title="Deterministic impact analysis",
                    detail=(
                        "Not run — no semantic delta to close over System Intent.\n"
                        "Requirements: (none)\nConstraints: (none)\n"
                        "Design: (none)\nEvidence: (none)"
                    ),
                    status="done",
                ),
                PipelineStep(
                    id="validation_rules",
                    actor="system",
                    title="Deterministic validation rules",
                    detail="Not run — no proposal created.",
                    status="done",
                ),
                PipelineStep(
                    id="human",
                    actor="human",
                    title="Human decision gate",
                    detail=(
                        "No ChangeProposal created. Baseline unchanged."
                        " No requirements or constraints implicated."
                        + unc_bit
                    ),
                    status="awaiting",
                ),
            ]
        )
        return steps

    if blocked_after == "validate" and blocked_detail:
        steps.append(
            PipelineStep(
                id="validate",
                actor="system",
                title="Semantic validation",
                detail=blocked_detail,
                status="blocked",
            )
        )
        return steps

    steps.append(
        PipelineStep(
            id="validate",
            actor="system",
            title="Semantic validation",
            detail=(
                "Checked operation targets and claimed old-values against "
                f"baseline {baseline_version}."
            ),
            status="done",
        )
    )

    if proposal is None:
        steps.append(
            PipelineStep(
                id="impact",
                actor="system",
                title="Deterministic impact analysis",
                detail="Proposal build did not complete.",
                status="blocked",
            )
        )
        return steps

    impacts = list(getattr(proposal, "impacts", None) or [])
    validations = list(getattr(proposal, "validations", None) or [])
    operations = list(getattr(proposal, "operations", None) or [])
    agent_ops = [
        o
        for o in operations
        if _origin(o) == OperationOrigin.AGENT_INTERPRETATION.value
    ]
    rule_ops = [
        o for o in operations if _origin(o) == OperationOrigin.DETERMINISTIC_RULE.value
    ]

    impact_detail = _bucket_impacts(impacts, entity_types)
    impact_detail += (
        f"\nInterpreter ops: {len(agent_ops)}; deterministic stale ops: {len(rule_ops)}."
    )
    steps.append(
        PipelineStep(
            id="impact",
            actor="system",
            title="Deterministic impact analysis",
            detail=impact_detail,
            status="done",
        )
    )

    if validations:
        outcomes = []
        for validation in validations:
            code = getattr(validation, "code", "") or getattr(validation, "rule_id", "")
            outcome = getattr(validation, "outcome", "")
            outcome_s = outcome.value if hasattr(outcome, "value") else str(outcome)
            outcomes.append(f"{code}={outcome_s}")
        val_detail = "Ran constraint rules: " + "; ".join(outcomes) + "."
    else:
        val_detail = "No additional validation findings recorded for this proposal."
    steps.append(
        PipelineStep(
            id="validation_rules",
            actor="system",
            title="Deterministic validation rules",
            detail=val_detail,
            status="done",
        )
    )

    steps.append(
        PipelineStep(
            id="human",
            actor="human",
            title="Human decision gate",
            detail=(
                f"ChangeProposal #{getattr(proposal, 'id', '?')} is AWAITING_REVIEW. "
                "Accept is required to mutate the CURRENT baseline — "
                "graph overlays are proposal analysis only."
            ),
            status="awaiting",
        )
    )
    return steps


def human_decision_step(
    decision: str, *, new_baseline_version: str | None
) -> PipelineStep:
    if decision.upper() == "ACCEPT":
        detail = "Human ACCEPTED. New CURRENT baseline" + (
            f" {new_baseline_version}." if new_baseline_version else "."
        )
    else:
        detail = "Human REJECTED. Proposal discarded; baseline unchanged."
    return PipelineStep(
        id="human_decision",
        actor="human",
        title="Human decision applied",
        detail=detail,
        status="done",
    )
