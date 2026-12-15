"""Compute prompt freshness against CURRENT baseline."""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.domain.models import PromptArtifact
from app.prompting.fingerprints import entity_fingerprint, relation_fingerprint
from app.repositories import baselines as baseline_repo
from app.repositories import intent as intent_repo

FRESHNESS_CURRENT = "CURRENT"
FRESHNESS_REUSABLE = "REUSABLE"
FRESHNESS_STALE = "STALE"


def compute_freshness(session: Session, artifact: PromptArtifact) -> str:
    current = baseline_repo.get_current_baseline(session)
    if current is None:
        return FRESHNESS_STALE
    if artifact.baseline_id == current.id:
        return FRESHNESS_CURRENT

    entities = {
        e.entity_key: e
        for e in intent_repo.list_entities_for_baseline(session, current.id)
    }
    id_to_key = {e.id: e.entity_key for e in entities.values()}
    relations = {
        r.relation_key: r
        for r in intent_repo.list_relations_for_baseline(session, current.id)
    }

    for source in artifact.sources:
        if source.source_type == "ENTITY":
            entity = entities.get(source.source_key)
            if entity is None:
                return FRESHNESS_STALE
            if entity_fingerprint(entity) != source.source_fingerprint:
                return FRESHNESS_STALE
        elif source.source_type == "RELATION":
            relation = relations.get(source.source_key)
            if relation is None:
                return FRESHNESS_STALE
            source_key = id_to_key.get(relation.source_entity_id)
            target_key = id_to_key.get(relation.target_entity_id)
            if source_key is None or target_key is None:
                return FRESHNESS_STALE
            fp = relation_fingerprint(
                relation, source_key=source_key, target_key=target_key
            )
            if fp != source.source_fingerprint:
                return FRESHNESS_STALE
        else:
            continue

    return FRESHNESS_REUSABLE
