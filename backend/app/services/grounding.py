"""Build structured grounding claims from interpreter operation drafts."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.domain.enums import OperationType
from app.repositories import intent as intent_repo
from app.services.interpretation import InterpretationResult, OperationDraft


class GroundingClaim(BaseModel):
    kind: str
    entity_key: str | None = None
    entity_type: str | None = None
    field: str | None = None
    old_value: Any = None
    new_value: Any = None
    summary: str


def _entity_types(session: Session, baseline_id: int) -> dict[str, str]:
    return {
        e.entity_key: e.entity_type
        for e in intent_repo.list_entities_for_baseline(session, baseline_id)
    }


def _format_value(value: Any) -> str:
    if value is None:
        return "∅"
    if isinstance(value, str):
        return value
    return repr(value)


def _claims_from_update(
    draft: OperationDraft, types: dict[str, str]
) -> list[GroundingClaim]:
    key = draft.target_entity_key
    etype = types.get(key) if key else None
    payload = draft.payload or {}
    claims: list[GroundingClaim] = []

    for field_path, change in payload.items():
        if not isinstance(change, dict) or "new" not in change:
            continue
        old = change.get("old")
        new = change.get("new")
        type_bit = f" ({etype})" if etype else ""
        summary = (
            f"UPDATE {key}{type_bit} {field_path}: "
            f"{_format_value(old)} → {_format_value(new)}"
        )
        claims.append(
            GroundingClaim(
                kind=OperationType.UPDATE_ENTITY.value,
                entity_key=key,
                entity_type=etype,
                field=field_path,
                old_value=old,
                new_value=new,
                summary=summary,
            )
        )

    if claims:
        return claims

    type_bit = f" ({etype})" if etype else ""
    return [
        GroundingClaim(
            kind=OperationType.UPDATE_ENTITY.value,
            entity_key=key,
            entity_type=etype,
            field=None,
            old_value=None,
            new_value=None,
            summary=f"UPDATE {key}{type_bit}",
        )
    ]


def _claim_from_draft(draft: OperationDraft, types: dict[str, str]) -> list[GroundingClaim]:
    op = draft.operation_type
    payload = draft.payload or {}

    if op == OperationType.UPDATE_ENTITY.value:
        return _claims_from_update(draft, types)

    if op == OperationType.CREATE_ENTITY.value:
        key = payload.get("entity_key") or draft.target_entity_key
        etype = payload.get("entity_type") or (types.get(key) if key else None)
        type_bit = f" ({etype})" if etype else ""
        return [
            GroundingClaim(
                kind=op,
                entity_key=key,
                entity_type=etype,
                field=None,
                old_value=None,
                new_value=None,
                summary=f"CREATE {key}{type_bit}",
            )
        ]

    if op == OperationType.SUPERSEDE_ENTITY.value:
        new_key = draft.target_entity_key
        old_key = payload.get("superseded_entity_key")
        new_type = types.get(new_key) if new_key else payload.get("entity_type")
        return [
            GroundingClaim(
                kind=op,
                entity_key=new_key,
                entity_type=new_type,
                field=None,
                old_value=old_key,
                new_value=new_key,
                summary=f"SUPERSEDE {old_key} → {new_key}",
            )
        ]

    if op == OperationType.CREATE_RELATION.value:
        source = payload.get("source_entity_key")
        target = payload.get("target_entity_key")
        rel = payload.get("relation_type")
        return [
            GroundingClaim(
                kind=op,
                entity_key=target,
                entity_type=None,
                field=None,
                old_value=source,
                new_value=target,
                summary=f"CREATE_RELATION {source} —{rel}→ {target}",
            )
        ]

    return [
        GroundingClaim(
            kind=op,
            entity_key=draft.target_entity_key,
            entity_type=types.get(draft.target_entity_key)
            if draft.target_entity_key
            else None,
            field=None,
            old_value=None,
            new_value=None,
            summary=f"{op} {draft.target_entity_key or ''}".strip(),
        )
    ]


def build_structured_grounding(
    session: Session,
    baseline_id: int,
    interpretation: InterpretationResult,
) -> list[GroundingClaim]:
    if not interpretation.operation_drafts:
        unc = interpretation.uncertainties
        detail = (
            f"none — {unc[0]}" if unc else "none — no semantic delta identified"
        )
        return [
            GroundingClaim(
                kind="NONE",
                entity_key=None,
                entity_type=None,
                field=None,
                old_value=None,
                new_value=None,
                summary=f"Grounded claim: {detail}",
            )
        ]

    types = _entity_types(session, baseline_id)
    claims: list[GroundingClaim] = []
    for draft in interpretation.operation_drafts:
        claims.extend(_claim_from_draft(draft, types))
    return claims


def grounding_summaries(claims: list[GroundingClaim]) -> list[str]:
    return [c.summary for c in claims]
