"""Semantic validation of interpretation results against current baseline."""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.domain.enums import OperationType
from app.repositories import intent as intent_repo
from app.services.interpretation import InterpretationError, InterpretationResult, OperationDraft
from app.services.interpretation_schema import (
    ALLOWED_ENTITY_TYPES,
    ALLOWED_OPERATION_TYPES,
    ALLOWED_RELATION_TYPES,
)


def _nested_get(attributes: dict, field_path: str) -> object | None:
    parts = field_path.split(".")
    if parts[0] != "attributes" or len(parts) < 2:
        return None
    cursor: object = attributes
    for part in parts[1:]:
        if not isinstance(cursor, dict):
            return None
        cursor = cursor.get(part)
    return cursor


def validate_interpretation_result(
    session: Session,
    baseline_id: int,
    result: InterpretationResult,
) -> None:
    """Raise InterpretationError when semantic validation fails."""
    entities = {
        e.entity_key: e
        for e in intent_repo.list_entities_for_baseline(session, baseline_id)
    }

    for draft in result.operation_drafts:
        op = draft.operation_type
        if op not in ALLOWED_OPERATION_TYPES:
            raise InterpretationError(f"Invalid operation_type: {op}")

        payload = draft.payload or {}

        if op == OperationType.UPDATE_ENTITY.value:
            key = draft.target_entity_key
            if not key or key not in entities:
                raise InterpretationError(
                    f"UPDATE_ENTITY target {key!r} does not exist in baseline"
                )
            entity = entities[key]
            for field_path, change in payload.items():
                if not isinstance(change, dict) or "new" not in change:
                    continue
                if "old" in change:
                    current = _nested_get(entity.attributes or {}, field_path)
                    if current != change["old"]:
                        raise InterpretationError(
                            f"Old-value mismatch for {key}.{field_path}: "
                            f"baseline has {current!r}, model claimed {change['old']!r}",
                            code="OLD_VALUE_MISMATCH",
                            claim={
                                "entity_key": key,
                                "field": field_path,
                                "claimed_old": change["old"],
                                "claimed_new": change.get("new"),
                                "baseline_value": current,
                            },
                        )

        elif op == OperationType.CREATE_ENTITY.value:
            key = payload.get("entity_key") or draft.target_entity_key
            if not key:
                raise InterpretationError("CREATE_ENTITY missing entity_key")
            if key in entities:
                raise InterpretationError(
                    f"CREATE_ENTITY {key!r} already exists in baseline"
                )
            etype = payload.get("entity_type")
            if etype not in ALLOWED_ENTITY_TYPES:
                raise InterpretationError(f"Unsupported entity_type: {etype!r}")

        elif op == OperationType.CREATE_RELATION.value:
            source = payload.get("source_entity_key")
            target = payload.get("target_entity_key")
            rel_type = payload.get("relation_type")
            if rel_type not in ALLOWED_RELATION_TYPES:
                raise InterpretationError(f"Unsupported relation_type: {rel_type!r}")
            for endpoint in (source, target):
                if endpoint and endpoint not in entities and not _will_be_created(
                    endpoint, result.operation_drafts
                ):
                    raise InterpretationError(
                        f"CREATE_RELATION endpoint {endpoint!r} not found in baseline "
                        "or preceding CREATE_ENTITY"
                    )

        elif op == OperationType.SUPERSEDE_ENTITY.value:
            new_key = draft.target_entity_key
            old_key = payload.get("superseded_entity_key")
            if not new_key or not old_key:
                raise InterpretationError("SUPERSEDE_ENTITY missing entity keys")
            if old_key not in entities:
                raise InterpretationError(
                    f"SUPERSEDE superseded entity {old_key!r} not in baseline"
                )
            if new_key not in entities and not _will_be_created(
                new_key, result.operation_drafts
            ):
                raise InterpretationError(
                    f"SUPERSEDE replacement entity {new_key!r} not found"
                )


def _will_be_created(key: str, drafts: list[OperationDraft]) -> bool:
    for draft in drafts:
        if draft.operation_type != OperationType.CREATE_ENTITY.value:
            continue
        payload = draft.payload or {}
        created = payload.get("entity_key") or draft.target_entity_key
        if created == key:
            return True
    return False
