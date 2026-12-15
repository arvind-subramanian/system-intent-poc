from copy import deepcopy

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.domain.enums import (
    BaselineStatus,
    DecisionType,
    EntityStatus,
    OperationType,
    ProposalStatus,
    RelationType,
)
from app.domain.models import (
    ChangeOperation,
    ChangeProposal,
    Decision,
    IntentEntity,
    IntentRelation,
    SystemIntentBaseline,
)
from app.repositories import baselines as baseline_repo
from app.repositories import intent as intent_repo
from app.seed.baseline import SEED_ENTITIES, SEED_RELATIONS, relation_key


class ProposalDecisionError(Exception):
    def __init__(self, message: str, status_code: int = 409) -> None:
        super().__init__(message)
        self.status_code = status_code


def ensure_baseline_seeded(session: Session) -> SystemIntentBaseline:
    """Idempotently seed baseline v1 when no baseline exists."""
    existing = baseline_repo.get_current_baseline(session)
    if existing is not None:
        return existing

    if baseline_repo.count_baselines(session) > 0:
        raise RuntimeError("Baselines exist but none is marked CURRENT")

    baseline = SystemIntentBaseline(
        version="v1",
        parent_baseline_id=None,
        status=BaselineStatus.CURRENT,
    )
    session.add(baseline)
    session.flush()

    entities_by_key: dict[str, IntentEntity] = {}
    for seed in SEED_ENTITIES:
        entity = IntentEntity(
            entity_key=seed.entity_key,
            baseline_id=baseline.id,
            entity_type=seed.entity_type.value,
            title=seed.title,
            canonical_text=seed.canonical_text,
            attributes=dict(seed.attributes),
            status=EntityStatus.ACTIVE.value,
        )
        session.add(entity)
        entities_by_key[seed.entity_key] = entity

    session.flush()

    for seed in SEED_RELATIONS:
        source = entities_by_key[seed.source_key]
        target = entities_by_key[seed.target_key]
        session.add(
            IntentRelation(
                relation_key=relation_key(
                    seed.source_key, seed.relation_type, seed.target_key
                ),
                baseline_id=baseline.id,
                source_entity_id=source.id,
                relation_type=seed.relation_type.value,
                target_entity_id=target.id,
                rationale=None,
            )
        )

    session.commit()
    session.refresh(baseline)
    return baseline


def _next_version(session: Session) -> str:
    versions = session.scalars(select(SystemIntentBaseline.version)).all()
    max_n = 0
    for version in versions:
        if version.startswith("v") and version[1:].isdigit():
            max_n = max(max_n, int(version[1:]))
    return f"v{max_n + 1}"


def _set_nested_attribute(entity: IntentEntity, field_path: str, value: object) -> None:
    parts = field_path.split(".")
    if parts[0] != "attributes" or len(parts) < 2:
        raise ProposalDecisionError(
            f"Unsupported update field path: {field_path}", status_code=400
        )

    attributes = deepcopy(entity.attributes or {})
    cursor: dict = attributes
    for part in parts[1:-1]:
        next_value = cursor.get(part)
        if not isinstance(next_value, dict):
            next_value = {}
            cursor[part] = next_value
        cursor = next_value
    cursor[parts[-1]] = value
    entity.attributes = attributes


def _apply_operation(
    session: Session,
    baseline_id: int,
    entity_by_key: dict[str, IntentEntity],
    operation: ChangeOperation,
) -> None:
    op_type = operation.operation_type
    payload = operation.payload or {}

    if op_type == OperationType.CREATE_ENTITY.value:
        key = payload.get("entity_key") or operation.target_entity_key
        if not key:
            raise ProposalDecisionError(
                "CREATE_ENTITY requires entity_key", status_code=400
            )
        entity = IntentEntity(
            entity_key=key,
            baseline_id=baseline_id,
            entity_type=payload["entity_type"],
            title=payload["title"],
            canonical_text=payload["canonical_text"],
            attributes=deepcopy(payload.get("attributes", {})),
            status=EntityStatus.ACTIVE.value,
        )
        session.add(entity)
        session.flush()
        entity_by_key[key] = entity
        return

    if op_type == OperationType.CREATE_RELATION.value:
        source_key = payload["source_entity_key"]
        target_key = payload["target_entity_key"]
        rel_type = payload["relation_type"]
        source = entity_by_key.get(source_key)
        target = entity_by_key.get(target_key)
        if source is None or target is None:
            raise ProposalDecisionError(
                f"CREATE_RELATION endpoints not found: {source_key} -> {target_key}",
                status_code=400,
            )
        session.add(
            IntentRelation(
                relation_key=relation_key(source_key, rel_type, target_key),
                baseline_id=baseline_id,
                source_entity_id=source.id,
                relation_type=rel_type,
                target_entity_id=target.id,
                rationale=operation.rationale,
            )
        )
        return

    if op_type == OperationType.SUPERSEDE_ENTITY.value:
        new_key = operation.target_entity_key
        old_key = payload.get("superseded_entity_key")
        if not new_key or not old_key:
            raise ProposalDecisionError(
                "SUPERSEDE_ENTITY requires target and superseded_entity_key",
                status_code=400,
            )
        source = entity_by_key.get(new_key)
        target = entity_by_key.get(old_key)
        if source is None or target is None:
            raise ProposalDecisionError(
                f"SUPERSEDE_ENTITY endpoints not found: {new_key} -> {old_key}",
                status_code=400,
            )
        session.add(
            IntentRelation(
                relation_key=relation_key(
                    new_key, RelationType.SUPERSEDES.value, old_key
                ),
                baseline_id=baseline_id,
                source_entity_id=source.id,
                relation_type=RelationType.SUPERSEDES.value,
                target_entity_id=target.id,
                rationale=operation.rationale,
            )
        )
        return

    if not operation.target_entity_key:
        raise ProposalDecisionError(
            f"{operation.operation_type} requires target_entity_key", status_code=400
        )

    entity = entity_by_key.get(operation.target_entity_key)
    if entity is None:
        raise ProposalDecisionError(
            f"Target entity not found: {operation.target_entity_key}",
            status_code=400,
        )

    if op_type == OperationType.UPDATE_ENTITY.value:
        for field_path, change in payload.items():
            if not isinstance(change, dict) or "new" not in change:
                raise ProposalDecisionError(
                    f"Invalid payload for field {field_path}", status_code=400
                )
            _set_nested_attribute(entity, field_path, change["new"])
        return

    if op_type == OperationType.MARK_EVIDENCE_STALE.value:
        entity.status = EntityStatus.STALE.value
        return

    raise ProposalDecisionError(
        f"Unsupported operation type: {operation.operation_type}",
        status_code=400,
    )

def accept_proposal(
    session: Session,
    proposal: ChangeProposal,
    comment: str | None = None,
) -> SystemIntentBaseline:
    if proposal.status != ProposalStatus.AWAITING_REVIEW.value:
        raise ProposalDecisionError(
            f"Proposal is not awaiting review (status={proposal.status})"
        )

    current = baseline_repo.get_current_baseline(session)
    if current is None:
        raise ProposalDecisionError("No current baseline", status_code=404)
    if proposal.baseline_id != current.id:
        raise ProposalDecisionError(
            "Proposal baseline is not the current baseline",
        )

    operations = sorted(proposal.operations, key=lambda op: op.sequence)
    if not operations:
        raise ProposalDecisionError("Proposal has no operations", status_code=400)

    new_baseline = SystemIntentBaseline(
        version=_next_version(session),
        parent_baseline_id=current.id,
        status=BaselineStatus.CURRENT,
    )
    session.add(new_baseline)
    session.flush()

    old_entities = intent_repo.list_entities_for_baseline(session, current.id)
    id_map: dict[int, int] = {}
    entity_by_key: dict[str, IntentEntity] = {}

    for old in old_entities:
        cloned = IntentEntity(
            entity_key=old.entity_key,
            baseline_id=new_baseline.id,
            entity_type=old.entity_type,
            title=old.title,
            canonical_text=old.canonical_text,
            attributes=deepcopy(old.attributes or {}),
            status=old.status,
        )
        session.add(cloned)
        session.flush()
        id_map[old.id] = cloned.id
        entity_by_key[cloned.entity_key] = cloned

    old_relations = intent_repo.list_relations_for_baseline(session, current.id)
    for old in old_relations:
        session.add(
            IntentRelation(
                relation_key=old.relation_key,
                baseline_id=new_baseline.id,
                source_entity_id=id_map[old.source_entity_id],
                relation_type=old.relation_type,
                target_entity_id=id_map[old.target_entity_id],
                rationale=old.rationale,
            )
        )

    for operation in operations:
        _apply_operation(session, new_baseline.id, entity_by_key, operation)

    current.status = BaselineStatus.HISTORICAL.value
    proposal.status = ProposalStatus.ACCEPTED.value
    session.add(
        Decision(
            proposal_id=proposal.id,
            decision=DecisionType.ACCEPT.value,
            comment=comment,
        )
    )
    session.commit()
    session.refresh(new_baseline)
    return new_baseline


def reject_proposal(
    session: Session,
    proposal: ChangeProposal,
    comment: str | None = None,
) -> ChangeProposal:
    if proposal.status != ProposalStatus.AWAITING_REVIEW.value:
        raise ProposalDecisionError(
            f"Proposal is not awaiting review (status={proposal.status})"
        )

    proposal.status = ProposalStatus.REJECTED.value
    session.add(
        Decision(
            proposal_id=proposal.id,
            decision=DecisionType.REJECT.value,
            comment=comment,
        )
    )
    session.commit()
    session.refresh(proposal)
    return proposal
