from pathlib import Path

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.domain.models import Base, SourceArtifact
from app.repositories.artifacts import create_text_artifact
from app.services.baseline_service import ensure_baseline_seeded
from app.services.grounding import build_structured_grounding
from app.services.interpretation import FixtureInterpretationService
from app.services.interpretation_context import build_text_context, build_image_context
from app.services.pipeline_trace import build_pipeline_trace


SCENARIO_1 = (
    "We are onboarding enterprise customers whose documents can contain up to 100 pages."
)
SCENARIO_3 = (
    "Standup notes: no change to document size assumptions or architecture. "
    "Discussed sprint capacity only."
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


def test_grounding_scenario_1_update(session):
    baseline = ensure_baseline_seeded(session)
    artifact = create_text_artifact(session, SCENARIO_1)
    context = build_text_context(session, baseline.id, baseline.version)
    interpretation = FixtureInterpretationService().interpret_text(
        artifact, context, SCENARIO_1
    )
    claims = build_structured_grounding(session, baseline.id, interpretation)
    assert len(claims) == 1
    claim = claims[0]
    assert claim.kind == "UPDATE_ENTITY"
    assert claim.entity_key == "A-DOCSIZE-01"
    assert claim.entity_type == "Assumption"
    assert claim.field == "attributes.max_pages"
    assert claim.old_value == 10
    assert claim.new_value == 100
    assert "10" in claim.summary and "100" in claim.summary


def test_grounding_scenario_3_none(session):
    baseline = ensure_baseline_seeded(session)
    artifact = create_text_artifact(session, SCENARIO_3)
    context = build_text_context(session, baseline.id, baseline.version)
    interpretation = FixtureInterpretationService().interpret_text(
        artifact, context, SCENARIO_3
    )
    claims = build_structured_grounding(session, baseline.id, interpretation)
    assert len(claims) == 1
    assert claims[0].kind == "NONE"
    assert "none" in claims[0].summary.lower()


def test_grounding_image_has_create_or_supersede(session, tmp_path):
    baseline = ensure_baseline_seeded(session)
    img = tmp_path / "architecture_external_model.png"
    img.write_bytes(b"fake-png")
    artifact = SourceArtifact(
        modality="IMAGE",
        filename="architecture_external_model.png",
        mime_type="image/png",
        storage_path=str(img),
    )
    context = build_image_context(session, baseline.id, baseline.version)
    interpretation = FixtureInterpretationService().interpret_image(artifact, context)
    claims = build_structured_grounding(session, baseline.id, interpretation)
    kinds = {c.kind for c in claims}
    assert "CREATE_ENTITY" in kinds or "SUPERSEDE_ENTITY" in kinds
    assert "NONE" not in kinds


def test_pipeline_impact_buckets_requirements_constraints(session):
    from app.services.proposal_builder import build_proposal_from_interpretation

    baseline = ensure_baseline_seeded(session)
    artifact = create_text_artifact(session, SCENARIO_1)
    context = build_text_context(session, baseline.id, baseline.version)
    interpretation = FixtureInterpretationService().interpret_text(
        artifact, context, SCENARIO_1
    )
    grounding = build_structured_grounding(session, baseline.id, interpretation)
    proposal = build_proposal_from_interpretation(session, artifact.id, interpretation)
    from app.repositories import proposals as proposal_repo
    from app.repositories import intent as intent_repo

    loaded = proposal_repo.get_proposal(session, proposal.id)
    entity_types = {
        e.entity_key: e.entity_type
        for e in intent_repo.list_entities_for_baseline(session, baseline.id)
    }
    trace = build_pipeline_trace(
        artifact_modality="TEXT",
        artifact_filename=artifact.filename,
        baseline_version=baseline.version,
        interpretation=interpretation,
        proposal=loaded,
        grounding=grounding,
        entity_types=entity_types,
    )
    interpret = next(s for s in trace if s.id == "interpret")
    assert "Grounded claim:" in interpret.detail
    assert "Scenario" not in interpret.detail.split("\n")[0] or "Grounded" in interpret.detail
    impact = next(s for s in trace if s.id == "impact")
    assert "Requirements:" in impact.detail
    assert "Constraints:" in impact.detail
    assert "R-LATENCY-01" in impact.detail
    assert "C-COST-01" in impact.detail
