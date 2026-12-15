"""Live AI interpretation via provider adapter."""

from __future__ import annotations

import json
import logging
from pathlib import Path

from pydantic import ValidationError

from app.domain.models import SourceArtifact
from app.services.interpretation import (
    InterpretationError,
    InterpretationResult,
    InterpretationService,
)
from app.services.interpretation_context import InterpretationContext
from app.services.interpretation_provider import (
    InterpretationProvider,
    ProviderError,
    get_interpretation_provider,
)
from app.services.interpretation_schema import parse_live_json

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """You interpret engineering artifacts against an existing System Intent baseline.
Return ONLY valid JSON matching this schema:
{
  "observations": [
    {"observation_type": "STATEMENT"|"DESIGN_OBSERVATION", "summary": "...", "confidence": 0.0-1.0}
  ],
  "candidate_changes": [
    {
      "operation_type": "UPDATE_ENTITY",
      "target_entity_key": "A-DOCSIZE-01",
      "field": "attributes.max_pages",
      "old_value": 10,
      "new_value": 100,
      "reason": "Artifact changes the expected document-size profile."
    }
  ],
  "uncertainties": [{"summary": "..."}]
}
Use the key "operation_type" (not "operation" or "type") for every candidate change.
Use only allowed operation types: CREATE_ENTITY, UPDATE_ENTITY, CREATE_RELATION, SUPERSEDE_ENTITY.
Do NOT determine evidence staleness, dependency impacts, or constraint violations.
For UPDATE_ENTITY use field, old_value, new_value from baseline context.
For SUPERSEDE_ENTITY: target_entity_key is the NEW entity, superseded_entity_key is the OLD entity.
For CREATE_RELATION include source_entity_key, relation_type, target_entity_key.
If genuinely ambiguous, return empty candidate_changes and list uncertainties.
"""


def _context_block(context: InterpretationContext) -> str:
    return json.dumps(
        {
            "baseline_version": context.baseline_version,
            "scenario_hint": context.scenario_hint,
            "relevant_entities": [e.model_dump() for e in context.relevant_entities],
            "relevant_relationships": [
                r.model_dump() for r in context.relevant_relationships
            ],
            "allowed_entity_types": context.allowed_entity_types,
            "allowed_operation_types": context.allowed_operation_types,
            "allowed_relation_types": context.allowed_relation_types,
        },
        indent=2,
    )


class LiveInterpretationService(InterpretationService):
    def __init__(self, provider: InterpretationProvider | None = None) -> None:
        self._provider_override = provider

    def _resolve_provider(self) -> InterpretationProvider:
        if self._provider_override is not None:
            return self._provider_override
        return get_interpretation_provider()

    def _call_and_parse(
        self,
        *,
        user_prompt: str,
        image_bytes: bytes | None = None,
        image_mime: str = "image/png",
    ) -> InterpretationResult:
        logger.info(
            "live interpretation started modality=%s",
            "image" if image_bytes else "text",
        )
        try:
            provider = self._resolve_provider()
            raw = provider.complete_json(
                system_prompt=SYSTEM_PROMPT,
                user_prompt=user_prompt,
                image_bytes=image_bytes,
                image_mime=image_mime,
            )
        except ProviderError as exc:
            logger.warning("live interpretation provider error: %s", exc)
            raise InterpretationError(str(exc)) from exc

        try:
            result = parse_live_json(raw, interpretation_mode="live")
            logger.info(
                "live interpretation parsed ops=%d uncertainties=%d",
                len(result.operation_drafts),
                len(result.uncertainties),
            )
            return result
        except ValidationError as exc:
            logger.warning("live interpretation schema validation failed")
            raise InterpretationError(f"Invalid model output schema: {exc}") from exc

    def interpret_text(
        self,
        artifact: SourceArtifact,
        context: InterpretationContext,
        text: str,
    ) -> InterpretationResult:
        user_prompt = (
            f"System Intent context:\n{_context_block(context)}\n\n"
            f"Text artifact ({artifact.filename}):\n{text}\n\n"
            "Propose structured observations and candidate_changes."
        )
        return self._call_and_parse(user_prompt=user_prompt)

    def interpret_image(
        self,
        artifact: SourceArtifact,
        context: InterpretationContext,
    ) -> InterpretationResult:
        path = Path(artifact.storage_path)
        if not path.exists():
            raise InterpretationError(
                f"Image artifact not found at {artifact.storage_path}"
            )
        image_bytes = path.read_bytes()
        user_prompt = (
            f"System Intent context:\n{_context_block(context)}\n\n"
            f"Architecture image artifact: {artifact.filename}\n\n"
            "Propose structured observations and candidate_changes for architecture delta."
        )
        return self._call_and_parse(
            user_prompt=user_prompt,
            image_bytes=image_bytes,
            image_mime=artifact.mime_type or "image/png",
        )
