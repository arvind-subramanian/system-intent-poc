from copy import deepcopy

from sqlalchemy.orm import Session

from app.domain.enums import EntityStatus, OperationType
from app.domain.models import ChangeOperation, IntentEntity, ValidationResult
from app.repositories import intent as intent_repo
from app.rules.residency import ValidationDraft, rule_003_data_residency


def _entity_snapshot(entity: IntentEntity) -> IntentEntity:
    return IntentEntity(
        entity_key=entity.entity_key,
        baseline_id=entity.baseline_id,
        entity_type=entity.entity_type,
        title=entity.title,
        canonical_text=entity.canonical_text,
        attributes=deepcopy(entity.attributes or {}),
        status=entity.status,
    )


def simulate_candidate_entities(
    session: Session,
    baseline_id: int,
    agent_operations: list[ChangeOperation],
) -> dict[str, IntentEntity]:
    entities = intent_repo.list_entities_for_baseline(session, baseline_id)
    by_key = {entity.entity_key: _entity_snapshot(entity) for entity in entities}

    for operation in sorted(agent_operations, key=lambda op: op.sequence):
        op_type = operation.operation_type
        payload = operation.payload or {}

        if op_type == OperationType.CREATE_ENTITY.value:
            key = payload.get("entity_key") or operation.target_entity_key
            if not key:
                continue
            by_key[key] = IntentEntity(
                entity_key=key,
                baseline_id=baseline_id,
                entity_type=payload["entity_type"],
                title=payload["title"],
                canonical_text=payload["canonical_text"],
                attributes=deepcopy(payload.get("attributes", {})),
                status=EntityStatus.ACTIVE.value,
            )
        elif op_type == OperationType.UPDATE_ENTITY.value:
            key = operation.target_entity_key
            if not key or key not in by_key:
                continue
            entity = by_key[key]
            for field_path, change in payload.items():
                if isinstance(change, dict) and "new" in change:
                    parts = field_path.split(".")
                    if parts[0] == "attributes" and len(parts) >= 2:
                        attrs = deepcopy(entity.attributes or {})
                        cursor: dict = attrs
                        for part in parts[1:-1]:
                            nxt = cursor.get(part)
                            if not isinstance(nxt, dict):
                                nxt = {}
                                cursor[part] = nxt
                            cursor = nxt
                        cursor[parts[-1]] = change["new"]
                        entity.attributes = attrs

    return by_key


def validate_proposal(
    session: Session,
    baseline_id: int,
    agent_operations: list[ChangeOperation],
) -> list[ValidationDraft]:
    candidate = simulate_candidate_entities(session, baseline_id, agent_operations)
    return [rule_003_data_residency(candidate)]


def persist_validations(
    session: Session, proposal_id: int, drafts: list[ValidationDraft]
) -> list[ValidationResult]:
    rows: list[ValidationResult] = []
    for draft in drafts:
        row = ValidationResult(
            proposal_id=proposal_id,
            rule_id=draft.rule_id,
            code=draft.code,
            outcome=draft.outcome.value,
            severity=draft.severity.value,
            message=draft.message,
            affected_entity_keys=list(draft.affected_entity_keys),
        )
        session.add(row)
        rows.append(row)
    return rows
