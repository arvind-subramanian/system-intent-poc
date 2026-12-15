from sqlalchemy import select
from sqlalchemy.orm import Session

from app.domain.enums import BaselineStatus
from app.domain.models import SystemIntentBaseline


def get_current_baseline(session: Session) -> SystemIntentBaseline | None:
    return session.scalar(
        select(SystemIntentBaseline).where(
            SystemIntentBaseline.status == BaselineStatus.CURRENT
        )
    )


def get_baseline_by_id(session: Session, baseline_id: int) -> SystemIntentBaseline | None:
    return session.get(SystemIntentBaseline, baseline_id)


def count_baselines(session: Session) -> int:
    return len(session.scalars(select(SystemIntentBaseline)).all())
