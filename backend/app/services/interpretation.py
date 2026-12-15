from __future__ import annotations

import json
import os
from abc import ABC, abstractmethod
from pathlib import Path

from pydantic import BaseModel, Field

from app.domain.models import SourceArtifact
from app.services.interpretation_context import InterpretationContext


class ObservationDraft(BaseModel):
    observation_type: str
    summary: str
    confidence: float
    structured_payload: dict = Field(default_factory=dict)


class OperationDraft(BaseModel):
    operation_type: str
    target_entity_key: str | None = None
    payload: dict = Field(default_factory=dict)
    reason: str


class InterpretationResult(BaseModel):
    observations: list[ObservationDraft]
    operation_drafts: list[OperationDraft]
    uncertainties: list[str] = Field(default_factory=list)
    interpretation_mode: str = "fixture"
    interpretation_source: str = "FIXTURE"
    scenario_label: str | None = None


class InterpretationError(Exception):
    """Raised when input cannot be interpreted or fails semantic validation."""

    def __init__(
        self,
        message: str,
        *,
        code: str = "INTERPRETATION_ERROR",
        claim: dict | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.claim = claim


class InterpretationService(ABC):
    @abstractmethod
    def interpret_text(
        self,
        artifact: SourceArtifact,
        context: InterpretationContext,
        text: str,
    ) -> InterpretationResult:
        raise NotImplementedError

    @abstractmethod
    def interpret_image(
        self,
        artifact: SourceArtifact,
        context: InterpretationContext,
    ) -> InterpretationResult:
        raise NotImplementedError


def normalize_text(text: str) -> str:
    return " ".join(text.strip().lower().split())


def _load_fixture(name: str) -> dict:
    path = Path(__file__).resolve().parent.parent / "fixtures" / name
    return json.loads(path.read_text(encoding="utf-8"))


def _parse_fixture(raw: dict) -> InterpretationResult:
    from app.services.interpretation_schema import (
        CandidateChange,
        InterpretationUncertainty,
        LiveInterpretationPayload,
        ObservationCandidate,
        live_payload_to_result,
    )

    observations = [
        ObservationCandidate.model_validate(o) for o in raw.get("observations", [])
    ]
    drafts_raw = raw.get("operation_drafts") or raw.get("candidate_changes", [])
    candidate_changes: list[CandidateChange] = []
    for item in drafts_raw:
        if "field" in item and "payload" not in item:
            candidate_changes.append(
                CandidateChange(
                    operation_type=item["operation_type"],
                    target_entity_key=item.get("target_entity_key"),
                    field=item["field"],
                    old_value=item["old_value"],
                    new_value=item["new_value"],
                    reason=item.get("reason", ""),
                )
            )
        elif item.get("operation_type") == "UPDATE_ENTITY" and "payload" in item:
            payload = item["payload"]
            for field_path, change in payload.items():
                candidate_changes.append(
                    CandidateChange(
                        operation_type="UPDATE_ENTITY",
                        target_entity_key=item.get("target_entity_key"),
                        field=field_path,
                        old_value=change.get("old"),
                        new_value=change.get("new"),
                        reason=item.get("reason", ""),
                    )
                )
        else:
            candidate_changes.append(CandidateChange.model_validate(item))

    uncertainties = [
        InterpretationUncertainty(summary=u)
        if isinstance(u, str)
        else InterpretationUncertainty.model_validate(u)
        for u in raw.get("uncertainties", [])
    ]
    payload = LiveInterpretationPayload(
        observations=observations,
        candidate_changes=candidate_changes,
        uncertainties=uncertainties,
    )
    return live_payload_to_result(payload, interpretation_mode="fixture")


class FixtureInterpretationService(InterpretationService):
    def __init__(self) -> None:
        # Ordered: more specific / Scenario 1 first, then no-change control.
        self._text_fixtures = [
            _load_fixture("text_long_documents.json"),
            _load_fixture("text_no_structural_change.json"),
        ]
        self._image_fixture = _load_fixture("image_external_model.json")

    def interpret_text(
        self,
        artifact: SourceArtifact,
        context: InterpretationContext,
        text: str,
    ) -> InterpretationResult:
        del artifact, context
        normalized = normalize_text(text)
        for fixture in self._text_fixtures:
            needle = fixture["match"]["normalized_contains"]
            if needle in normalized:
                result = _parse_fixture(fixture)
                result.interpretation_source = "FIXTURE"
                result.scenario_label = fixture.get("label")
                return result
        raise InterpretationError(
            "No fixture match for this text. Fixture mode supports the curated "
            "demo scenarios only (document-size assumption or no-change standup note)."
        )

    def interpret_image(
        self,
        artifact: SourceArtifact,
        context: InterpretationContext,
    ) -> InterpretationResult:
        del context
        expected = self._image_fixture["match"]["filename"]
        if Path(artifact.filename).name != expected:
            raise InterpretationError(
                f"No fixture match for image {artifact.filename!r}. "
                f"Fixture mode supports {expected!r} only."
            )
        if not Path(artifact.storage_path).exists():
            raise InterpretationError(
                f"Image artifact not found at {artifact.storage_path}"
            )
        result = _parse_fixture(self._image_fixture)
        result.interpretation_source = "FIXTURE"
        result.scenario_label = self._image_fixture.get("label")
        return result


# Runtime mode override (UI toggle); defaults from environment.
_runtime_mode: str | None = None


def get_interpretation_mode() -> str:
    global _runtime_mode
    if _runtime_mode is not None:
        return _runtime_mode
    return os.environ.get("INTERPRETATION_MODE", "fixture").lower()


def set_interpretation_mode(mode: str) -> str:
    global _runtime_mode
    normalized = mode.lower()
    if normalized not in {"fixture", "live", "llm"}:
        raise InterpretationError(
            f"Unsupported interpretation mode: {mode!r}. Use fixture or live."
        )
    _runtime_mode = normalized
    return normalized


def get_interpretation_service() -> InterpretationService:
    mode = get_interpretation_mode()
    if mode == "fixture":
        return FixtureInterpretationService()
    if mode in {"live", "llm"}:
        from app.services.interpretation_live import LiveInterpretationService

        return LiveInterpretationService()
    raise InterpretationError(
        f"Unsupported INTERPRETATION_MODE={mode!r}. Use fixture or live."
    )
