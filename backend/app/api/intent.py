from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.db import get_session
from app.repositories import baselines as baseline_repo
from app.repositories import intent as intent_repo

router = APIRouter(prefix="/api/intent", tags=["intent"])


class BaselineOut(BaseModel):
    version: str
    status: str
    created_at: str


class EntityOut(BaseModel):
    entity_key: str
    entity_type: str
    title: str
    canonical_text: str
    attributes: dict = Field(default_factory=dict)
    status: str


class RelationOut(BaseModel):
    relation_key: str
    relation_type: str
    source_entity_key: str
    target_entity_key: str
    rationale: str | None = None


class GraphOut(BaseModel):
    baseline: BaselineOut
    entities: list[EntityOut]
    relations: list[RelationOut]


class EntityDetailOut(BaseModel):
    baseline: BaselineOut
    entity: EntityOut
    relations: list[RelationOut]


def _baseline_out(baseline) -> BaselineOut:
    return BaselineOut(
        version=baseline.version,
        status=baseline.status,
        created_at=baseline.created_at.isoformat(),
    )


def _entity_out(entity) -> EntityOut:
    return EntityOut(
        entity_key=entity.entity_key,
        entity_type=entity.entity_type,
        title=entity.title,
        canonical_text=entity.canonical_text,
        attributes=entity.attributes or {},
        status=entity.status,
    )


def _relation_out(relation, entities_by_id: dict[int, object]) -> RelationOut:
    source = entities_by_id[relation.source_entity_id]
    target = entities_by_id[relation.target_entity_id]
    return RelationOut(
        relation_key=relation.relation_key,
        relation_type=relation.relation_type,
        source_entity_key=source.entity_key,
        target_entity_key=target.entity_key,
        rationale=relation.rationale,
    )


def _require_current_baseline(session: Session):
    baseline = baseline_repo.get_current_baseline(session)
    if baseline is None:
        raise HTTPException(status_code=404, detail="No current baseline")
    return baseline


@router.get("/baseline", response_model=BaselineOut)
def get_baseline(session: Session = Depends(get_session)) -> BaselineOut:
    baseline = _require_current_baseline(session)
    return _baseline_out(baseline)


@router.get("/graph", response_model=GraphOut)
def get_graph(session: Session = Depends(get_session)) -> GraphOut:
    baseline = _require_current_baseline(session)
    entities = intent_repo.list_entities_for_baseline(session, baseline.id)
    relations = intent_repo.list_relations_for_baseline(session, baseline.id)
    entities_by_id = {e.id: e for e in entities}
    return GraphOut(
        baseline=_baseline_out(baseline),
        entities=[_entity_out(e) for e in entities],
        relations=[_relation_out(r, entities_by_id) for r in relations],
    )


@router.get("/entities/{entity_key}", response_model=EntityDetailOut)
def get_entity(entity_key: str, session: Session = Depends(get_session)) -> EntityDetailOut:
    baseline = _require_current_baseline(session)
    entity = intent_repo.get_entity_by_key(session, baseline.id, entity_key)
    if entity is None:
        raise HTTPException(status_code=404, detail=f"Entity not found: {entity_key}")

    all_entities = intent_repo.list_entities_for_baseline(session, baseline.id)
    entities_by_id = {e.id: e for e in all_entities}
    relations = intent_repo.list_incident_relations(session, baseline.id, entity.id)
    return EntityDetailOut(
        baseline=_baseline_out(baseline),
        entity=_entity_out(entity),
        relations=[_relation_out(r, entities_by_id) for r in relations],
    )
