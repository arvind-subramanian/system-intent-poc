from pathlib import Path

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app.domain.models import Base, IntentEntity, SourceArtifact, SystemIntentBaseline
from app.repositories.artifacts import create_text_artifact, read_artifact_text
from app.services.baseline_service import ensure_baseline_seeded
from app.services.interpretation import (
    FixtureInterpretationService,
    InterpretationError,
)
from app.services.interpretation_context import build_text_context
from app.services.proposal_builder import build_proposal_from_interpretation


SCENARIO_1_TEXT = (
    "We are onboarding enterprise customers whose documents can contain up to 100 pages."
)


@pytest.fixture()
def session(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("INTERPRETATION_MODE", "fixture")
    db_path = tmp_path / "test.db"
    engine = create_engine(
        f"sqlite:///{db_path}",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    with Session() as s:
        ensure_baseline_seeded(s)
        yield s


def _text_artifact(session, text: str = SCENARIO_1_TEXT) -> SourceArtifact:
    return create_text_artifact(session, text)


def test_fixture_maps_scenario_1_text(session):
    artifact = _text_artifact(session)
    baseline = ensure_baseline_seeded(session)
    context = build_text_context(session, baseline.id, baseline.version)
    result = FixtureInterpretationService().interpret_text(
        artifact, context, SCENARIO_1_TEXT
    )
    assert len(result.observations) == 1
    assert result.observations[0].observation_type == "STATEMENT"
    draft = result.operation_drafts[0]
    assert draft.target_entity_key == "A-DOCSIZE-01"
    assert draft.payload["attributes.max_pages"]["old"] == 10
    assert draft.payload["attributes.max_pages"]["new"] == 100
    assert result.interpretation_source == "FIXTURE"
    assert result.scenario_label and "Scenario 1" in result.scenario_label


SCENARIO_3_TEXT = (
    "Standup notes: no change to document size assumptions or architecture. "
    "Discussed sprint capacity only."
)


def test_fixture_maps_scenario_3_no_operations(session):
    artifact = _text_artifact(session, SCENARIO_3_TEXT)
    baseline = ensure_baseline_seeded(session)
    context = build_text_context(session, baseline.id, baseline.version)
    result = FixtureInterpretationService().interpret_text(
        artifact, context, SCENARIO_3_TEXT
    )
    assert result.operation_drafts == []
    assert len(result.observations) == 1
    assert result.uncertainties
    assert result.scenario_label and "no structural" in result.scenario_label.lower()


def test_fixture_rejects_unknown_text(session):
    artifact = _text_artifact(session, "Completely unrelated note.")
    baseline = ensure_baseline_seeded(session)
    context = build_text_context(session, baseline.id, baseline.version)
    with pytest.raises(InterpretationError):
        FixtureInterpretationService().interpret_text(
            artifact, context, "Completely unrelated note."
        )


def test_interpret_does_not_mutate_baseline(session):
    artifact = create_text_artifact(session, SCENARIO_1_TEXT)
    baseline = ensure_baseline_seeded(session)
    context = build_text_context(session, baseline.id, baseline.version)
    interpretation = FixtureInterpretationService().interpret_text(
        artifact, context, read_artifact_text(artifact)
    )
    build_proposal_from_interpretation(session, artifact.id, interpretation)

    entity = session.scalar(
        select(IntentEntity).where(IntentEntity.entity_key == "A-DOCSIZE-01")
    )
    assert entity is not None
    assert entity.attributes["max_pages"] == 10
    baselines = session.scalars(select(SystemIntentBaseline)).all()
    assert len(baselines) == 1
    assert baselines[0].status == "CURRENT"
