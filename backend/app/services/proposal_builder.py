from sqlalchemy.orm import Session

from app.domain.enums import OperationOrigin, ProposalStatus
from app.domain.models import ChangeOperation, ChangeProposal, Observation
from app.repositories import baselines as baseline_repo
from app.services.impact_analysis import analyze_proposal_impact, persist_impacts
from app.services.interpretation import InterpretationResult
from app.services.validation import persist_validations, validate_proposal


def persist_observation_only(
    session: Session,
    artifact_id: int,
    interpretation: InterpretationResult,
) -> Observation:
    if not interpretation.observations:
        raise ValueError("Interpretation produced no observations")
    primary = interpretation.observations[0]
    observation = Observation(
        artifact_id=artifact_id,
        observation_type=primary.observation_type,
        summary=primary.summary,
        structured_payload=dict(primary.structured_payload),
        confidence=primary.confidence,
    )
    session.add(observation)
    session.commit()
    session.refresh(observation)
    return observation


def build_proposal_from_interpretation(
    session: Session,
    artifact_id: int,
    interpretation: InterpretationResult,
) -> ChangeProposal:
    baseline = baseline_repo.get_current_baseline(session)
    if baseline is None:
        raise RuntimeError("No current baseline")

    if not interpretation.observations:
        raise ValueError("Interpretation produced no observations")
    if not interpretation.operation_drafts:
        raise ValueError("Interpretation produced no operation drafts")

    primary = interpretation.observations[0]
    observation = Observation(
        artifact_id=artifact_id,
        observation_type=primary.observation_type,
        summary=primary.summary,
        structured_payload=dict(primary.structured_payload),
        confidence=primary.confidence,
    )
    session.add(observation)
    session.flush()

    proposal = ChangeProposal(
        baseline_id=baseline.id,
        observation_id=observation.id,
        summary=primary.summary,
        status=ProposalStatus.AWAITING_REVIEW.value,
        rationale=interpretation.operation_drafts[0].reason,
    )
    session.add(proposal)
    session.flush()

    agent_operations: list[ChangeOperation] = []
    for index, draft in enumerate(interpretation.operation_drafts, start=1):
        operation = ChangeOperation(
            proposal_id=proposal.id,
            sequence=index,
            operation_type=draft.operation_type,
            origin=OperationOrigin.AGENT_INTERPRETATION.value,
            target_entity_key=draft.target_entity_key,
            payload=dict(draft.payload),
            rationale=draft.reason,
        )
        session.add(operation)
        agent_operations.append(operation)

    session.flush()

    analysis = analyze_proposal_impact(
        session,
        baseline_id=baseline.id,
        agent_operations=agent_operations,
        next_sequence=len(agent_operations) + 1,
    )
    persist_impacts(session, proposal.id, analysis.impacts)
    for stale_op in analysis.stale_operations:
        stale_op.proposal_id = proposal.id
        session.add(stale_op)

    validation_drafts = validate_proposal(session, baseline.id, agent_operations)
    persist_validations(session, proposal.id, validation_drafts)

    session.commit()
    session.refresh(proposal)
    return proposal
