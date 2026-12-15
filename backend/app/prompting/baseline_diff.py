"""Deterministic baseline diff by stable entity_key / relation_key."""

from __future__ import annotations

from dataclasses import dataclass, field

from sqlalchemy.orm import Session

from app.domain.models import IntentEntity, IntentRelation, SystemIntentBaseline
from app.prompting.fingerprints import entity_fingerprint, relation_fingerprint
from app.repositories import intent as intent_repo


@dataclass
class EntityDelta:
    entity_key: str
    change: str  # ADDED | MODIFIED | REMOVED
    before: dict | None = None
    after: dict | None = None


@dataclass
class RelationDelta:
    relation_key: str
    change: str
    before: dict | None = None
    after: dict | None = None


@dataclass
class BaselineDelta:
    from_baseline_id: int
    from_version: str
    to_baseline_id: int
    to_version: str
    entity_changes: list[EntityDelta] = field(default_factory=list)
    relation_changes: list[RelationDelta] = field(default_factory=list)


def _entity_snapshot(entity: IntentEntity) -> dict:
    return {
        "entity_key": entity.entity_key,
        "entity_type": entity.entity_type,
        "title": entity.title,
        "canonical_text": entity.canonical_text,
        "attributes": dict(entity.attributes or {}),
        "status": entity.status,
        "fingerprint": entity_fingerprint(entity),
    }


def _relation_snapshot(
    relation: IntentRelation, id_to_key: dict[int, str]
) -> dict:
    source = id_to_key[relation.source_entity_id]
    target = id_to_key[relation.target_entity_id]
    return {
        "relation_key": relation.relation_key,
        "source_entity_key": source,
        "relation_type": relation.relation_type,
        "target_entity_key": target,
        "rationale": relation.rationale,
        "fingerprint": relation_fingerprint(
            relation, source_key=source, target_key=target
        ),
    }


def diff_baselines(
    session: Session,
    parent: SystemIntentBaseline,
    current: SystemIntentBaseline,
) -> BaselineDelta:
    parent_entities = {
        e.entity_key: e
        for e in intent_repo.list_entities_for_baseline(session, parent.id)
    }
    current_entities = {
        e.entity_key: e
        for e in intent_repo.list_entities_for_baseline(session, current.id)
    }
    parent_id_to_key = {e.id: e.entity_key for e in parent_entities.values()}
    current_id_to_key = {e.id: e.entity_key for e in current_entities.values()}

    entity_changes: list[EntityDelta] = []
    all_keys = sorted(set(parent_entities) | set(current_entities))
    for key in all_keys:
        before = parent_entities.get(key)
        after = current_entities.get(key)
        if before is None and after is not None:
            entity_changes.append(
                EntityDelta(
                    entity_key=key,
                    change="ADDED",
                    after=_entity_snapshot(after),
                )
            )
        elif before is not None and after is None:
            entity_changes.append(
                EntityDelta(
                    entity_key=key,
                    change="REMOVED",
                    before=_entity_snapshot(before),
                )
            )
        elif before is not None and after is not None:
            if entity_fingerprint(before) != entity_fingerprint(after):
                entity_changes.append(
                    EntityDelta(
                        entity_key=key,
                        change="MODIFIED",
                        before=_entity_snapshot(before),
                        after=_entity_snapshot(after),
                    )
                )

    parent_relations = {
        r.relation_key: r
        for r in intent_repo.list_relations_for_baseline(session, parent.id)
    }
    current_relations = {
        r.relation_key: r
        for r in intent_repo.list_relations_for_baseline(session, current.id)
    }
    relation_changes: list[RelationDelta] = []
    for key in sorted(set(parent_relations) | set(current_relations)):
        before = parent_relations.get(key)
        after = current_relations.get(key)
        if before is None and after is not None:
            relation_changes.append(
                RelationDelta(
                    relation_key=key,
                    change="ADDED",
                    after=_relation_snapshot(after, current_id_to_key),
                )
            )
        elif before is not None and after is None:
            relation_changes.append(
                RelationDelta(
                    relation_key=key,
                    change="REMOVED",
                    before=_relation_snapshot(before, parent_id_to_key),
                )
            )
        elif before is not None and after is not None:
            before_fp = relation_fingerprint(
                before,
                source_key=parent_id_to_key[before.source_entity_id],
                target_key=parent_id_to_key[before.target_entity_id],
            )
            after_fp = relation_fingerprint(
                after,
                source_key=current_id_to_key[after.source_entity_id],
                target_key=current_id_to_key[after.target_entity_id],
            )
            if before_fp != after_fp:
                relation_changes.append(
                    RelationDelta(
                        relation_key=key,
                        change="MODIFIED",
                        before=_relation_snapshot(before, parent_id_to_key),
                        after=_relation_snapshot(after, current_id_to_key),
                    )
                )

    return BaselineDelta(
        from_baseline_id=parent.id,
        from_version=parent.version,
        to_baseline_id=current.id,
        to_version=current.version,
        entity_changes=entity_changes,
        relation_changes=relation_changes,
    )
