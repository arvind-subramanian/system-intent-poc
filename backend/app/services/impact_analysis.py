from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.domain.enums import OperationOrigin, OperationType
from app.domain.models import ChangeOperation, Impact, IntentEntity, IntentRelation
from app.repositories import intent as intent_repo
from app.rules.dependency import ImpactDraft, RelationEdge, rule_002_dependency_impact
from app.rules.evidence import rule_001_evidence_context_invalidation


@dataclass
class ImpactAnalysisResult:
    impacts: list[ImpactDraft]
    stale_operations: list[ChangeOperation]


def _invalidated_keys(operations: list[ChangeOperation]) -> set[str]:
    keys: set[str] = set()
    for operation in operations:
        if operation.operation_type == OperationType.UPDATE_ENTITY.value:
            if operation.target_entity_key:
                keys.add(operation.target_entity_key)
        elif operation.operation_type == OperationType.SUPERSEDE_ENTITY.value:
            superseded = (operation.payload or {}).get("superseded_entity_key")
            if superseded:
                keys.add(str(superseded))
    return keys


def _relation_edges(
    entities: list[IntentEntity], relations: list[IntentRelation]
) -> list[RelationEdge]:
    by_id = {entity.id: entity.entity_key for entity in entities}
    edges: list[RelationEdge] = []
    for relation in relations:
        source_key = by_id.get(relation.source_entity_id)
        target_key = by_id.get(relation.target_entity_id)
        if source_key is None or target_key is None:
            continue
        edges.append(
            RelationEdge(
                source_key=source_key,
                relation_type=relation.relation_type,
                target_key=target_key,
            )
        )
    return edges


def analyze_proposal_impact(
    session: Session,
    baseline_id: int,
    agent_operations: list[ChangeOperation],
    next_sequence: int,
) -> ImpactAnalysisResult:
    """Read-only traversal of the current baseline; does not mutate intent."""
    invalidated = _invalidated_keys(agent_operations)
    entities = intent_repo.list_entities_for_baseline(session, baseline_id)
    relations = intent_repo.list_relations_for_baseline(session, baseline_id)
    edges = _relation_edges(entities, relations)

    drafts = rule_002_dependency_impact(invalidated, edges) + rule_001_evidence_context_invalidation(
        invalidated, edges
    )

    unique: dict[tuple, ImpactDraft] = {}
    for draft in drafts:
        key = (
            draft.affected_entity_key,
            draft.impact_type.value,
            tuple(draft.reasoning_path),
        )
        unique[key] = draft
    impacts = list(unique.values())

    stale_ops: list[ChangeOperation] = []
    sequence = next_sequence
    seen_stale: set[str] = set()
    for draft in impacts:
        if draft.impact_type.value != "EVIDENCE_STALE":
            continue
        if draft.affected_entity_key in seen_stale:
            continue
        seen_stale.add(draft.affected_entity_key)
        stale_ops.append(
            ChangeOperation(
                sequence=sequence,
                operation_type=OperationType.MARK_EVIDENCE_STALE.value,
                origin=OperationOrigin.DETERMINISTIC_RULE.value,
                target_entity_key=draft.affected_entity_key,
                payload={"status": {"old": "active", "new": "stale"}},
                rationale=draft.explanation,
            )
        )
        sequence += 1

    return ImpactAnalysisResult(impacts=impacts, stale_operations=stale_ops)


def persist_impacts(
    session: Session, proposal_id: int, drafts: list[ImpactDraft]
) -> list[Impact]:
    rows: list[Impact] = []
    for draft in drafts:
        row = Impact(
            proposal_id=proposal_id,
            source_entity_key=draft.source_entity_key,
            affected_entity_key=draft.affected_entity_key,
            impact_type=draft.impact_type.value,
            reasoning_path=list(draft.reasoning_path),
            explanation=draft.explanation,
            deterministic=draft.deterministic,
        )
        session.add(row)
        rows.append(row)
    return rows
