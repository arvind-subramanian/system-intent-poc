"""Build focused System Intent context for live interpretation."""

from __future__ import annotations

from pydantic import BaseModel, Field

from sqlalchemy.orm import Session

from app.domain.enums import OperationType
from app.domain.models import IntentEntity, IntentRelation
from app.repositories import intent as intent_repo

TEXT_CONTEXT_KEYS = (
    "A-DOCSIZE-01",
    "R-LATENCY-01",
    "C-COST-01",
    "D-CHUNKING-01",
)

IMAGE_CONTEXT_KEYS = (
    "D-MODEL-01",
    "SE-MODEL-A-01",
    "SE-PIPELINE-01",
    "C-RESIDENCY-01",
)


class EntityContextOut(BaseModel):
    entity_key: str
    entity_type: str
    title: str
    canonical_text: str
    attributes: dict = Field(default_factory=dict)


class RelationContextOut(BaseModel):
    source_entity_key: str
    relation_type: str
    target_entity_key: str


class InterpretationContext(BaseModel):
    baseline_version: str
    relevant_entities: list[EntityContextOut]
    relevant_relationships: list[RelationContextOut]
    allowed_entity_types: list[str]
    allowed_operation_types: list[str]
    allowed_relation_types: list[str]
    scenario_hint: str = ""


def _entity_out(entity: IntentEntity) -> EntityContextOut:
    return EntityContextOut(
        entity_key=entity.entity_key,
        entity_type=entity.entity_type,
        title=entity.title,
        canonical_text=entity.canonical_text,
        attributes=dict(entity.attributes or {}),
    )


def _relations_for_keys(
    entities: list[IntentEntity],
    relations: list[IntentRelation],
    keys: set[str],
) -> list[RelationContextOut]:
    by_id = {e.id: e.entity_key for e in entities}
    out: list[RelationContextOut] = []
    for rel in relations:
        source = by_id.get(rel.source_entity_id)
        target = by_id.get(rel.target_entity_id)
        if source is None or target is None:
            continue
        if source in keys or target in keys:
            out.append(
                RelationContextOut(
                    source_entity_key=source,
                    relation_type=rel.relation_type,
                    target_entity_key=target,
                )
            )
    return out


def _build_context(
    session: Session,
    baseline_id: int,
    baseline_version: str,
    entity_keys: tuple[str, ...],
    scenario_hint: str,
) -> InterpretationContext:
    all_entities = intent_repo.list_entities_for_baseline(session, baseline_id)
    all_relations = intent_repo.list_relations_for_baseline(session, baseline_id)
    key_set = set(entity_keys)
    relevant = [e for e in all_entities if e.entity_key in key_set]

    from app.domain.enums import EntityType, OperationType, RelationType

    allowed_ops = {
        OperationType.CREATE_ENTITY.value,
        OperationType.UPDATE_ENTITY.value,
        OperationType.CREATE_RELATION.value,
        OperationType.SUPERSEDE_ENTITY.value,
    }

    return InterpretationContext(
        baseline_version=baseline_version,
        relevant_entities=[_entity_out(e) for e in relevant],
        relevant_relationships=_relations_for_keys(all_entities, all_relations, key_set),
        allowed_entity_types=[t.value for t in EntityType],
        allowed_operation_types=sorted(allowed_ops),
        allowed_relation_types=[t.value for t in RelationType],
        scenario_hint=scenario_hint,
    )


def build_text_context(
    session: Session, baseline_id: int, baseline_version: str
) -> InterpretationContext:
    return _build_context(
        session,
        baseline_id,
        baseline_version,
        TEXT_CONTEXT_KEYS,
        "Text scenario: map document-size statements to existing assumptions.",
    )


def build_image_context(
    session: Session, baseline_id: int, baseline_version: str
) -> InterpretationContext:
    return _build_context(
        session,
        baseline_id,
        baseline_version,
        IMAGE_CONTEXT_KEYS,
        "Image scenario: detect architecture changes, new elements, supersession.",
    )
