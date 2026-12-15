"""LLM-facing interpretation schema and normalization to internal OperationDraft."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field, field_validator

from app.domain.enums import EntityType, OperationType, RelationType
from app.services.interpretation import InterpretationResult, ObservationDraft, OperationDraft


ALLOWED_OPERATION_TYPES = {
    OperationType.CREATE_ENTITY.value,
    OperationType.UPDATE_ENTITY.value,
    OperationType.CREATE_RELATION.value,
    OperationType.SUPERSEDE_ENTITY.value,
}

ALLOWED_ENTITY_TYPES = {t.value for t in EntityType}
ALLOWED_RELATION_TYPES = {t.value for t in RelationType}
ALLOWED_OBSERVATION_TYPES = {"STATEMENT", "DESIGN_OBSERVATION", "MEASUREMENT"}


class ObservationCandidate(BaseModel):
    observation_type: str
    summary: str
    confidence: float = Field(ge=0.0, le=1.0)
    source_reference: str | None = None
    structured_payload: dict[str, Any] = Field(default_factory=dict)

    @field_validator("observation_type")
    @classmethod
    def check_observation_type(cls, value: str) -> str:
        if value not in ALLOWED_OBSERVATION_TYPES:
            raise ValueError(f"Unsupported observation_type: {value}")
        return value


class InterpretationUncertainty(BaseModel):
    summary: str


class CandidateChange(BaseModel):
    operation_type: str
    target_entity_key: str | None = None
    reason: str = ""
    # UPDATE_ENTITY flat form
    field: str | None = None
    old_value: Any = None
    new_value: Any = None
    # CREATE_ENTITY flat form
    entity_key: str | None = None
    entity_type: str | None = None
    title: str | None = None
    canonical_text: str | None = None
    attributes: dict[str, Any] | None = None
    # CREATE_RELATION flat form
    source_entity_key: str | None = None
    relation_type: str | None = None
    # SUPERSEDE spec-style alternate form
    replacement_entity_key: str | None = None
    superseded_entity_key: str | None = None
    # Generic nested payload (Slice 3 internal shape)
    payload: dict[str, Any] | None = None

    @field_validator("operation_type")
    @classmethod
    def check_operation_type(cls, value: str) -> str:
        if value not in ALLOWED_OPERATION_TYPES:
            raise ValueError(f"Unsupported operation_type: {value}")
        return value


class LiveInterpretationPayload(BaseModel):
    observations: list[ObservationCandidate]
    candidate_changes: list[CandidateChange] = Field(default_factory=list)
    uncertainties: list[InterpretationUncertainty] = Field(default_factory=list)


def _normalize_update(change: CandidateChange) -> OperationDraft:
    if change.payload and any("." in k for k in change.payload):
        return OperationDraft(
            operation_type=change.operation_type,
            target_entity_key=change.target_entity_key,
            payload=dict(change.payload),
            reason=change.reason,
        )
    if not change.field:
        raise ValueError("UPDATE_ENTITY requires field or payload")
    return OperationDraft(
        operation_type=change.operation_type,
        target_entity_key=change.target_entity_key,
        payload={
            change.field: {"old": change.old_value, "new": change.new_value},
        },
        reason=change.reason,
    )


def _normalize_create(change: CandidateChange) -> OperationDraft:
    key = change.entity_key or change.target_entity_key
    if change.payload:
        payload = dict(change.payload)
        key = payload.get("entity_key") or key
    else:
        if not key or not change.entity_type:
            raise ValueError("CREATE_ENTITY requires entity_key and entity_type")
        payload = {
            "entity_key": key,
            "entity_type": change.entity_type,
            "title": change.title or key,
            "canonical_text": change.canonical_text or change.title or key,
            "attributes": dict(change.attributes or {}),
        }
    return OperationDraft(
        operation_type=change.operation_type,
        target_entity_key=key,
        payload=payload,
        reason=change.reason,
    )


def _normalize_relation(change: CandidateChange) -> OperationDraft:
    if change.payload:
        payload = dict(change.payload)
    else:
        payload = {
            "source_entity_key": change.source_entity_key,
            "relation_type": change.relation_type,
            "target_entity_key": change.target_entity_key,
        }
    target = change.target_entity_key or payload.get("source_entity_key")
    return OperationDraft(
        operation_type=change.operation_type,
        target_entity_key=target,
        payload=payload,
        reason=change.reason,
    )


def _normalize_supersede(change: CandidateChange) -> OperationDraft:
    if change.payload and change.payload.get("superseded_entity_key"):
        new_key = change.target_entity_key
        return OperationDraft(
            operation_type=change.operation_type,
            target_entity_key=new_key,
            payload={"superseded_entity_key": change.payload["superseded_entity_key"]},
            reason=change.reason,
        )
    # Spec-style: target=old, replacement=new
    if change.replacement_entity_key and change.target_entity_key:
        return OperationDraft(
            operation_type=change.operation_type,
            target_entity_key=change.replacement_entity_key,
            payload={"superseded_entity_key": change.target_entity_key},
            reason=change.reason,
        )
    if change.superseded_entity_key and change.target_entity_key:
        return OperationDraft(
            operation_type=change.operation_type,
            target_entity_key=change.target_entity_key,
            payload={"superseded_entity_key": change.superseded_entity_key},
            reason=change.reason,
        )
    raise ValueError("SUPERSEDE_ENTITY requires superseded and replacement entity keys")


def normalize_candidate_change(change: CandidateChange) -> OperationDraft:
    op = change.operation_type
    if op == OperationType.UPDATE_ENTITY.value:
        return _normalize_update(change)
    if op == OperationType.CREATE_ENTITY.value:
        return _normalize_create(change)
    if op == OperationType.CREATE_RELATION.value:
        return _normalize_relation(change)
    if op == OperationType.SUPERSEDE_ENTITY.value:
        return _normalize_supersede(change)
    raise ValueError(f"Unsupported operation_type: {op}")


def live_payload_to_result(
    payload: LiveInterpretationPayload,
    *,
    interpretation_mode: str = "live",
) -> InterpretationResult:
    observations = [
        ObservationDraft(
            observation_type=o.observation_type,
            summary=o.summary,
            confidence=o.confidence,
            structured_payload=dict(o.structured_payload),
        )
        for o in payload.observations
    ]
    operation_drafts = [normalize_candidate_change(c) for c in payload.candidate_changes]
    uncertainties = [u.summary for u in payload.uncertainties]
    return InterpretationResult(
        observations=observations,
        operation_drafts=operation_drafts,
        uncertainties=uncertainties,
        interpretation_mode=interpretation_mode,
        interpretation_source="AI_INTERPRETED",
    )


def _coerce_candidate_change(item: Any) -> Any:
    if not isinstance(item, dict):
        return item
    change = dict(item)
    if "operation_type" not in change:
        if "operation" in change:
            change["operation_type"] = change.pop("operation")
        elif change.get("type") in ALLOWED_OPERATION_TYPES:
            change["operation_type"] = change.pop("type")
    elif "operation" in change:
        change.pop("operation", None)

    if "entity_key" not in change:
        for alias in ("entity", "element", "key"):
            if alias in change and isinstance(change[alias], str):
                change["entity_key"] = change.pop(alias)
                break

    if "entity_type" not in change:
        for alias in ("kind", "entityKind", "entity_kind"):
            if alias in change and isinstance(change[alias], str):
                value = change.pop(alias)
                if value in ALLOWED_ENTITY_TYPES:
                    change["entity_type"] = value
                break
        # Top-level element_type is often model_service (attribute), not EntityType —
        # only promote when it is a known System Intent entity type.
        if "entity_type" not in change and change.get("element_type") in ALLOWED_ENTITY_TYPES:
            change["entity_type"] = change.pop("element_type")

    if (
        change.get("operation_type") == OperationType.CREATE_ENTITY.value
        and not change.get("target_entity_key")
        and change.get("entity_key")
    ):
        change["target_entity_key"] = change["entity_key"]

    if change.get("operation_type") == OperationType.SUPERSEDE_ENTITY.value:
        if "superseded_entity_key" not in change:
            for alias in ("superseded", "old_entity_key", "previous_entity_key"):
                if alias in change and isinstance(change[alias], str):
                    change["superseded_entity_key"] = change.pop(alias)
                    break
        if "replacement_entity_key" not in change:
            for alias in ("replacement", "new_entity_key"):
                if alias in change and isinstance(change[alias], str):
                    change["replacement_entity_key"] = change.pop(alias)
                    break

    return change


def _coerce_observation(item: Any) -> Any:
    if not isinstance(item, dict):
        return item
    observation = dict(item)
    if "observation_type" not in observation:
        type_alias = observation.get("type")
        if type_alias in ALLOWED_OBSERVATION_TYPES:
            observation["observation_type"] = observation.pop("type")
    return observation


def _coerce_uncertainty(item: Any) -> Any:
    if isinstance(item, str):
        return {"summary": item}
    return item


def coerce_live_raw(raw: dict[str, Any]) -> dict[str, Any]:
    """Normalize common LLM field-name aliases before strict validation."""
    coerced = dict(raw)
    if "observations" in coerced and isinstance(coerced["observations"], list):
        coerced["observations"] = [
            _coerce_observation(item) for item in coerced["observations"]
        ]
    if "candidate_changes" in coerced and isinstance(coerced["candidate_changes"], list):
        coerced["candidate_changes"] = [
            _coerce_candidate_change(item) for item in coerced["candidate_changes"]
        ]
    if "uncertainties" in coerced and isinstance(coerced["uncertainties"], list):
        coerced["uncertainties"] = [
            _coerce_uncertainty(item) for item in coerced["uncertainties"]
        ]
    return coerced


def parse_live_json(raw: dict[str, Any], *, interpretation_mode: str = "live") -> InterpretationResult:
    payload = LiveInterpretationPayload.model_validate(coerce_live_raw(raw))
    result = live_payload_to_result(payload, interpretation_mode=interpretation_mode)
    if interpretation_mode == "fixture":
        result.interpretation_source = "FIXTURE"
    return result
