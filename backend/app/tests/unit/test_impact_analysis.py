from pathlib import Path

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.domain.enums import OperationOrigin, OperationType
from app.domain.models import Base, ChangeOperation
from app.services.baseline_service import ensure_baseline_seeded
from app.services.impact_analysis import analyze_proposal_impact
from app.services.interpretation import FixtureInterpretationService
from app.services.validation import validate_proposal


@pytest.fixture()
def session(tmp_path: Path):
    engine = create_engine(
        f"sqlite:///{tmp_path / 'impact.db'}",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    with Session() as s:
        ensure_baseline_seeded(s)
        yield s


def test_scenario_1_impacts(session):
    baseline = ensure_baseline_seeded(session)
    agent_ops = [
        ChangeOperation(
            proposal_id=0,
            sequence=1,
            operation_type=OperationType.UPDATE_ENTITY.value,
            origin=OperationOrigin.AGENT_INTERPRETATION.value,
            target_entity_key="A-DOCSIZE-01",
            payload={"attributes.max_pages": {"old": 10, "new": 100}},
            rationale="test",
        )
    ]
    result = analyze_proposal_impact(
        session,
        baseline_id=baseline.id,
        agent_operations=agent_ops,
        next_sequence=2,
    )

    reviews = {
        d.affected_entity_key
        for d in result.impacts
        if d.impact_type.value == "REVIEW_REQUIRED"
    }
    stale = {
        d.affected_entity_key
        for d in result.impacts
        if d.impact_type.value == "EVIDENCE_STALE"
    }

    assert reviews == {"R-LATENCY-01", "C-COST-01", "D-CHUNKING-01"}
    assert stale == {"EV-LATENCY-01", "EV-COST-01"}
    assert "EV-ACCURACY-01" not in stale


def test_scenario_2_supersession_stale(session):
    baseline = ensure_baseline_seeded(session)
    agent_ops = [
        ChangeOperation(
            proposal_id=0,
            sequence=4,
            operation_type=OperationType.SUPERSEDE_ENTITY.value,
            origin=OperationOrigin.AGENT_INTERPRETATION.value,
            target_entity_key="D-MODEL-02",
            payload={"superseded_entity_key": "D-MODEL-01"},
            rationale="supersede",
        )
    ]
    result = analyze_proposal_impact(
        session,
        baseline_id=baseline.id,
        agent_operations=agent_ops,
        next_sequence=5,
    )
    stale = {
        d.affected_entity_key
        for d in result.impacts
        if d.impact_type.value == "EVIDENCE_STALE"
    }
    assert stale == {"EV-ACCURACY-01", "EV-LATENCY-01", "EV-COST-01"}


def test_image_fixture_operation_drafts(tmp_path: Path, session):
    img = tmp_path / "architecture_external_model.png"
    img.write_bytes(b"fake-png")
    from app.domain.models import SourceArtifact
    from app.services.interpretation_context import build_image_context

    artifact = SourceArtifact(
        modality="IMAGE",
        filename="architecture_external_model.png",
        mime_type="image/png",
        storage_path=str(img),
    )
    baseline = ensure_baseline_seeded(session)
    context = build_image_context(session, baseline.id, baseline.version)
    result = FixtureInterpretationService().interpret_image(artifact, context)
    assert len(result.operation_drafts) == 4
    types = [d.operation_type for d in result.operation_drafts]
    assert types == [
        "CREATE_ENTITY",
        "CREATE_ENTITY",
        "CREATE_RELATION",
        "SUPERSEDE_ENTITY",
    ]
    assert result.observations[0].observation_type == "DESIGN_OBSERVATION"


def test_rule_003_pass_on_baseline_only(session):
    baseline = ensure_baseline_seeded(session)
    drafts = validate_proposal(session, baseline.id, [])
    assert len(drafts) == 1
    assert drafts[0].outcome.value == "PASS"


def test_rule_003_fail_on_external_us_model(session):
    baseline = ensure_baseline_seeded(session)
    agent_ops = [
        ChangeOperation(
            proposal_id=0,
            sequence=1,
            operation_type=OperationType.CREATE_ENTITY.value,
            origin=OperationOrigin.AGENT_INTERPRETATION.value,
            target_entity_key="SE-MODEL-B-01",
            payload={
                "entity_key": "SE-MODEL-B-01",
                "entity_type": "SystemElement",
                "title": "Model-B",
                "canonical_text": "External Model-B",
                "attributes": {
                    "element_type": "model_service",
                    "hosting": "external",
                    "processing_region": "US",
                    "handles_confidential_documents": True,
                },
            },
            rationale="test",
        )
    ]
    drafts = validate_proposal(session, baseline.id, agent_ops)
    assert drafts[0].code == "DATA_RESIDENCY_VIOLATION"
    assert drafts[0].outcome.value == "FAIL"
    assert "SE-MODEL-B-01" in drafts[0].affected_entity_keys
