"""Deterministic fingerprinting for prompt source tracking."""

from __future__ import annotations

import hashlib
import json
from typing import Any

from app.domain.models import IntentEntity, IntentRelation


def _stable_json(payload: Any) -> str:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)


def sha256_hex(payload: Any) -> str:
    return hashlib.sha256(_stable_json(payload).encode("utf-8")).hexdigest()


def entity_fingerprint(entity: IntentEntity) -> str:
    return sha256_hex(
        {
            "entity_key": entity.entity_key,
            "entity_type": entity.entity_type,
            "title": entity.title,
            "canonical_text": entity.canonical_text,
            "attributes": entity.attributes or {},
            "status": entity.status,
        }
    )


def relation_fingerprint(
    relation: IntentRelation,
    *,
    source_key: str,
    target_key: str,
) -> str:
    return sha256_hex(
        {
            "relation_key": relation.relation_key,
            "source_entity_key": source_key,
            "relation_type": relation.relation_type,
            "target_entity_key": target_key,
            "rationale": relation.rationale or "",
        }
    )


def aggregate_fingerprint(fingerprints: list[str]) -> str:
    return sha256_hex(sorted(fingerprints))
