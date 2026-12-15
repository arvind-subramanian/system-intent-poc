from pathlib import Path

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.domain.enums import OperationType
from app.domain.models import Base, ChangeOperation
from app.services.baseline_service import ensure_baseline_seeded
from app.services.interpretation import InterpretationError, InterpretationResult, ObservationDraft, OperationDraft
from app.services.interpretation_validation import validate_interpretation_result


@pytest.fixture()
def session(tmp_path: Path):
    engine = create_engine(
        f"sqlite:///{tmp_path / 'validation.db'}",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    with Session() as s:
        ensure_baseline_seeded(s)
        yield s


def _result_with_update(key: str, old: int, new: int) -> InterpretationResult:
    return InterpretationResult(
        observations=[
            ObservationDraft(
                observation_type="STATEMENT",
                summary="test",
                confidence=0.9,
            )
        ],
        operation_drafts=[
            OperationDraft(
                operation_type=OperationType.UPDATE_ENTITY.value,
                target_entity_key=key,
                payload={f"attributes.max_pages": {"old": old, "new": new}},
                reason="test",
            )
        ],
    )


def test_rejects_unknown_entity(session):
    baseline = ensure_baseline_seeded(session)
    result = _result_with_update("A-MISSING-01", 10, 100)
    with pytest.raises(InterpretationError, match="does not exist"):
        validate_interpretation_result(session, baseline.id, result)


def test_rejects_old_value_mismatch(session):
    baseline = ensure_baseline_seeded(session)
    result = _result_with_update("A-DOCSIZE-01", 99, 100)
    with pytest.raises(InterpretationError, match="Old-value mismatch"):
        validate_interpretation_result(session, baseline.id, result)


def test_rejects_invalid_operation_type(session):
    baseline = ensure_baseline_seeded(session)
    result = InterpretationResult(
        observations=[
            ObservationDraft(
                observation_type="STATEMENT", summary="x", confidence=0.5
            )
        ],
        operation_drafts=[
            OperationDraft(
                operation_type="DELETE_ENTITY",
                target_entity_key="A-DOCSIZE-01",
                payload={},
                reason="bad",
            )
        ],
    )
    with pytest.raises(InterpretationError, match="Invalid operation_type"):
        validate_interpretation_result(session, baseline.id, result)


def test_accepts_valid_update(session):
    baseline = ensure_baseline_seeded(session)
    result = _result_with_update("A-DOCSIZE-01", 10, 100)
    validate_interpretation_result(session, baseline.id, result)
