import pytest

from app.services.interpretation_schema import (
    CandidateChange,
    LiveInterpretationPayload,
    ObservationCandidate,
    coerce_live_raw,
    normalize_candidate_change,
    parse_live_json,
)


def test_normalize_update_flat():
    change = CandidateChange(
        operation_type="UPDATE_ENTITY",
        target_entity_key="A-DOCSIZE-01",
        field="attributes.max_pages",
        old_value=10,
        new_value=100,
        reason="test",
    )
    draft = normalize_candidate_change(change)
    assert draft.payload["attributes.max_pages"]["new"] == 100


def test_normalize_supersede_spec_style():
    change = CandidateChange(
        operation_type="SUPERSEDE_ENTITY",
        target_entity_key="D-MODEL-01",
        replacement_entity_key="D-MODEL-02",
        reason="supersede",
    )
    draft = normalize_candidate_change(change)
    assert draft.target_entity_key == "D-MODEL-02"
    assert draft.payload["superseded_entity_key"] == "D-MODEL-01"


def test_parse_live_json_rejects_invalid_operation():
    raw = {
        "observations": [
            {
                "observation_type": "STATEMENT",
                "summary": "x",
                "confidence": 0.9,
            }
        ],
        "candidate_changes": [
            {"operation_type": "DELETE_EVERYTHING", "reason": "bad"}
        ],
        "uncertainties": [],
    }
    with pytest.raises(Exception):
        parse_live_json(raw)


def test_parse_live_json_uncertainty_only():
    raw = {
        "observations": [
            {
                "observation_type": "STATEMENT",
                "summary": "Documents may be larger.",
                "confidence": 0.7,
            }
        ],
        "candidate_changes": [],
        "uncertainties": [{"summary": "No specific page threshold given."}],
    }
    result = parse_live_json(raw)
    assert result.operation_drafts == []
    assert len(result.uncertainties) == 1


def test_parse_live_json_accepts_operation_alias():
    raw = {
        "observations": [
            {
                "observation_type": "STATEMENT",
                "summary": "Document size assumption should drop to 50 pages.",
                "confidence": 0.9,
            }
        ],
        "candidate_changes": [
            {
                "operation": "UPDATE_ENTITY",
                "target_entity_key": "A-DOCSIZE-01",
                "field": "attributes.max_pages",
                "old_value": 100,
                "new_value": 50,
                "reason": "Standup revised page limit.",
            }
        ],
        "uncertainties": [],
    }
    result = parse_live_json(raw)
    assert len(result.operation_drafts) == 1
    draft = result.operation_drafts[0]
    assert draft.operation_type == "UPDATE_ENTITY"
    assert draft.target_entity_key == "A-DOCSIZE-01"
    assert draft.payload["attributes.max_pages"]["old"] == 100
    assert draft.payload["attributes.max_pages"]["new"] == 50


def test_coerce_live_raw_maps_aliases_and_string_uncertainties():
    raw = {
        "observations": [
            {
                "type": "STATEMENT",
                "summary": "Seen in artifact",
                "confidence": 0.8,
            }
        ],
        "candidate_changes": [
            {
                "type": "UPDATE_ENTITY",
                "target_entity_key": "A-DOCSIZE-01",
                "field": "attributes.max_pages",
                "old_value": 10,
                "new_value": 100,
            }
        ],
        "uncertainties": ["Ambiguous threshold"],
    }
    coerced = coerce_live_raw(raw)
    assert coerced["observations"][0]["observation_type"] == "STATEMENT"
    assert "type" not in coerced["observations"][0]
    assert coerced["candidate_changes"][0]["operation_type"] == "UPDATE_ENTITY"
    assert "type" not in coerced["candidate_changes"][0]
    assert coerced["uncertainties"] == [{"summary": "Ambiguous threshold"}]

    result = parse_live_json(raw)
    assert result.operation_drafts[0].operation_type == "UPDATE_ENTITY"
    assert result.uncertainties == ["Ambiguous threshold"]


def test_parse_live_json_architecture_operation_aliases():
    """Live models often emit operation + element instead of operation_type + entity_key."""
    raw = {
        "observations": [
            {
                "observation_type": "DESIGN_OBSERVATION",
                "summary": "Architecture routes to external Model-B.",
                "confidence": 0.94,
            }
        ],
        "candidate_changes": [
            {
                "operation": "CREATE_ENTITY",
                "element": "SE-MODEL-B-01",
                "kind": "SystemElement",
                "title": "Model-B",
                "canonical_text": "External Model-B",
                "attributes": {
                    "element_type": "model_service",
                    "processing_region": "US",
                },
                "reason": "Diagram introduces Model-B.",
            },
            {
                "operation": "SUPERSEDE_ENTITY",
                "target_entity_key": "D-MODEL-02",
                "superseded": "D-MODEL-01",
                "reason": "New decision replaces Model-A.",
            },
        ],
        "uncertainties": [],
    }
    result = parse_live_json(raw)
    assert len(result.operation_drafts) == 2
    create, supersede = result.operation_drafts
    assert create.operation_type == "CREATE_ENTITY"
    assert create.target_entity_key == "SE-MODEL-B-01"
    assert create.payload["entity_type"] == "SystemElement"
    assert supersede.operation_type == "SUPERSEDE_ENTITY"
    assert supersede.target_entity_key == "D-MODEL-02"
    assert supersede.payload["superseded_entity_key"] == "D-MODEL-01"


def test_live_payload_create_entity():
    payload = LiveInterpretationPayload(
        observations=[
            ObservationCandidate(
                observation_type="DESIGN_OBSERVATION",
                summary="External model",
                confidence=0.9,
            )
        ],
        candidate_changes=[
            CandidateChange(
                operation_type="CREATE_ENTITY",
                entity_key="SE-MODEL-B-01",
                entity_type="SystemElement",
                title="Model-B",
                canonical_text="External Model-B",
                attributes={"element_type": "model_service", "processing_region": "US"},
                reason="new element",
            )
        ],
    )
    result = parse_live_json(payload.model_dump())
    assert result.operation_drafts[0].target_entity_key == "SE-MODEL-B-01"
