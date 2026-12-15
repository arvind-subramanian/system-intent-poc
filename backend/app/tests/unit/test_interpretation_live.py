from app.services.interpretation import InterpretationResult, ObservationDraft
from app.services.interpretation_live import LiveInterpretationService
from app.services.interpretation_provider import MockInterpretationProvider


def test_live_service_parses_mock_response():
    mock_response = {
        "observations": [
            {
                "observation_type": "STATEMENT",
                "summary": "Enterprise documents may reach 100 pages.",
                "confidence": 0.97,
            }
        ],
        "candidate_changes": [
            {
                "operation_type": "UPDATE_ENTITY",
                "target_entity_key": "A-DOCSIZE-01",
                "field": "attributes.max_pages",
                "old_value": 10,
                "new_value": 100,
                "reason": "Document size change.",
            }
        ],
        "uncertainties": [],
    }
    service = LiveInterpretationService(provider=MockInterpretationProvider(mock_response))

    class _Artifact:
        filename = "note.txt"
        storage_path = ""
        mime_type = "text/plain"

    from app.services.interpretation_context import InterpretationContext

    context = InterpretationContext(
        baseline_version="v1",
        relevant_entities=[],
        relevant_relationships=[],
        allowed_entity_types=[],
        allowed_operation_types=[],
        allowed_relation_types=[],
    )
    result = service.interpret_text(_Artifact(), context, "sample text")
    assert result.interpretation_source == "AI_INTERPRETED"
    assert result.operation_drafts[0].target_entity_key == "A-DOCSIZE-01"


def test_live_service_uncertainty_response():
    mock_response = {
        "observations": [
            {
                "observation_type": "STATEMENT",
                "summary": "Documents may be much larger.",
                "confidence": 0.6,
            }
        ],
        "candidate_changes": [],
        "uncertainties": [{"summary": "No specific threshold provided."}],
    }
    service = LiveInterpretationService(provider=MockInterpretationProvider(mock_response))

    class _Artifact:
        filename = "note.txt"
        storage_path = ""
        mime_type = "text/plain"

    from app.services.interpretation_context import InterpretationContext

    context = InterpretationContext(
        baseline_version="v1",
        relevant_entities=[],
        relevant_relationships=[],
        allowed_entity_types=[],
        allowed_operation_types=[],
        allowed_relation_types=[],
    )
    result = service.interpret_text(_Artifact(), context, "vague text")
    assert result.operation_drafts == []
    assert len(result.uncertainties) == 1
