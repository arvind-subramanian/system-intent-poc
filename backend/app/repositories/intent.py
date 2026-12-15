from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.domain.models import IntentEntity, IntentRelation


def list_entities_for_baseline(session: Session, baseline_id: int) -> list[IntentEntity]:
    return list(
        session.scalars(
            select(IntentEntity)
            .where(IntentEntity.baseline_id == baseline_id)
            .order_by(IntentEntity.entity_key)
        ).all()
    )


def list_relations_for_baseline(
    session: Session, baseline_id: int
) -> list[IntentRelation]:
    return list(
        session.scalars(
            select(IntentRelation)
            .where(IntentRelation.baseline_id == baseline_id)
            .order_by(IntentRelation.relation_key)
        ).all()
    )


def get_entity_by_key(
    session: Session, baseline_id: int, entity_key: str
) -> IntentEntity | None:
    return session.scalar(
        select(IntentEntity).where(
            IntentEntity.baseline_id == baseline_id,
            IntentEntity.entity_key == entity_key,
        )
    )


def list_incident_relations(
    session: Session, baseline_id: int, entity_id: int
) -> list[IntentRelation]:
    return list(
        session.scalars(
            select(IntentRelation)
            .where(
                IntentRelation.baseline_id == baseline_id,
                or_(
                    IntentRelation.source_entity_id == entity_id,
                    IntentRelation.target_entity_id == entity_id,
                ),
            )
            .order_by(IntentRelation.relation_key)
        ).all()
    )
