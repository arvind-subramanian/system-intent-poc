from pathlib import Path

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app.domain.models import Base, IntentEntity, IntentRelation, SystemIntentBaseline
from app.seed.baseline import SEED_ENTITIES, SEED_RELATIONS
from app.services.baseline_service import ensure_baseline_seeded


@pytest.fixture()
def session(tmp_path: Path):
    db_path = tmp_path / "test.db"
    engine = create_engine(
        f"sqlite:///{db_path}",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    with Session() as s:
        yield s


def test_seed_creates_exact_baseline(session):
    baseline = ensure_baseline_seeded(session)

    assert baseline.version == "v1"
    assert baseline.status == "CURRENT"

    entities = session.scalars(select(IntentEntity)).all()
    relations = session.scalars(select(IntentRelation)).all()

    assert len(entities) == len(SEED_ENTITIES)
    assert len(relations) == len(SEED_RELATIONS)

    keys = {e.entity_key for e in entities}
    assert keys == {e.entity_key for e in SEED_ENTITIES}

    assert "A-DOCSIZE-01" in keys
    assert "R-LATENCY-01" in keys
    assert "EV-ACCURACY-01" in keys


def test_seed_is_idempotent(session):
    ensure_baseline_seeded(session)
    ensure_baseline_seeded(session)

    baselines = session.scalars(select(SystemIntentBaseline)).all()
    entities = session.scalars(select(IntentEntity)).all()
    relations = session.scalars(select(IntentRelation)).all()

    assert len(baselines) == 1
    assert len(entities) == len(SEED_ENTITIES)
    assert len(relations) == len(SEED_RELATIONS)
