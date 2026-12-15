from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.db import get_session
from app.domain.enums import Modality
from app.repositories import artifacts as artifact_repo
from app.repositories import baselines as baseline_repo
from app.repositories import proposals as proposal_repo
from app.repositories.artifacts import (
    create_image_artifact,
    create_text_artifact,
    read_artifact_text,
)
from app.services.interpretation import (
    InterpretationError,
    InterpretationResult,
    get_interpretation_mode,
    get_interpretation_service,
    set_interpretation_mode,
)
from app.services.interpretation_config import (
    ProviderConfigError,
    ProviderConfigIn,
    PublicProviderConfig,
    get_public_config,
    set_provider_config,
)
from app.services.interpretation_context import build_image_context, build_text_context
from app.services.interpretation_validation import validate_interpretation_result
from app.services.grounding import GroundingClaim, build_structured_grounding
from app.services.pipeline_trace import PipelineStep, build_pipeline_trace
from app.services.proposal_builder import (
    build_proposal_from_interpretation,
    persist_observation_only,
)
from app.repositories import intent as intent_repo

router = APIRouter(tags=["artifacts"])


class TextArtifactIn(BaseModel):
    text: str = Field(min_length=1)
    filename: str = "note.txt"


class ArtifactOut(BaseModel):
    id: int
    modality: str
    filename: str
    mime_type: str
    storage_path: str
    created_at: str


class ObservationOut(BaseModel):
    id: int
    observation_type: str
    summary: str
    structured_payload: dict
    confidence: float
    created_at: str


class OperationOut(BaseModel):
    id: int
    sequence: int
    operation_type: str
    origin: str
    target_entity_key: str | None
    payload: dict
    rationale: str | None


class ImpactOut(BaseModel):
    id: int
    source_entity_key: str
    affected_entity_key: str
    impact_type: str
    reasoning_path: list[str]
    explanation: str
    deterministic: bool


class ValidationOut(BaseModel):
    id: int
    rule_id: str
    code: str
    outcome: str
    severity: str
    message: str
    affected_entity_keys: list[str]
    deterministic: bool = True


class ProposalSummaryOut(BaseModel):
    id: int
    baseline_id: int
    summary: str
    status: str
    rationale: str | None
    created_at: str
    operations: list[OperationOut]
    observation: ObservationOut
    impacts: list[ImpactOut] = Field(default_factory=list)
    validations: list[ValidationOut] = Field(default_factory=list)


class UncertaintyOut(BaseModel):
    summary: str


class PipelineStepOut(BaseModel):
    id: str
    actor: str
    title: str
    detail: str
    status: str


class GroundingClaimOut(BaseModel):
    kind: str
    entity_key: str | None = None
    entity_type: str | None = None
    field: str | None = None
    old_value: object | None = None
    new_value: object | None = None
    summary: str


class InterpretOut(BaseModel):
    artifact: ArtifactOut
    observations: list[ObservationOut]
    proposal: ProposalSummaryOut | None = None
    uncertainties: list[UncertaintyOut] = Field(default_factory=list)
    interpretation_mode: str
    interpretation_source: str
    pipeline_trace: list[PipelineStepOut] = Field(default_factory=list)
    structured_grounding: list[GroundingClaimOut] = Field(default_factory=list)


class InterpretationModeOut(BaseModel):
    mode: str


class InterpretationModeIn(BaseModel):
    mode: str


def _pipeline_out(steps: list[PipelineStep]) -> list[PipelineStepOut]:
    return [
        PipelineStepOut(
            id=step.id,
            actor=step.actor,
            title=step.title,
            detail=step.detail,
            status=step.status,
        )
        for step in steps
    ]


def _grounding_out(claims: list[GroundingClaim]) -> list[GroundingClaimOut]:
    return [
        GroundingClaimOut(
            kind=claim.kind,
            entity_key=claim.entity_key,
            entity_type=claim.entity_type,
            field=claim.field,
            old_value=claim.old_value,
            new_value=claim.new_value,
            summary=claim.summary,
        )
        for claim in claims
    ]


def _entity_type_map(session: Session, baseline_id: int) -> dict[str, str]:
    return {
        e.entity_key: e.entity_type
        for e in intent_repo.list_entities_for_baseline(session, baseline_id)
    }


def _artifact_out(artifact) -> ArtifactOut:
    return ArtifactOut(
        id=artifact.id,
        modality=artifact.modality,
        filename=artifact.filename,
        mime_type=artifact.mime_type,
        storage_path=artifact.storage_path,
        created_at=artifact.created_at.isoformat(),
    )


def _observation_out(observation) -> ObservationOut:
    return ObservationOut(
        id=observation.id,
        observation_type=observation.observation_type,
        summary=observation.summary,
        structured_payload=observation.structured_payload or {},
        confidence=observation.confidence,
        created_at=observation.created_at.isoformat(),
    )


def _operation_out(operation) -> OperationOut:
    return OperationOut(
        id=operation.id,
        sequence=operation.sequence,
        operation_type=operation.operation_type,
        origin=operation.origin,
        target_entity_key=operation.target_entity_key,
        payload=operation.payload or {},
        rationale=operation.rationale,
    )


def _impact_out(impact) -> ImpactOut:
    return ImpactOut(
        id=impact.id,
        source_entity_key=impact.source_entity_key,
        affected_entity_key=impact.affected_entity_key,
        impact_type=impact.impact_type,
        reasoning_path=list(impact.reasoning_path or []),
        explanation=impact.explanation,
        deterministic=bool(impact.deterministic),
    )


def _validation_out(validation) -> ValidationOut:
    return ValidationOut(
        id=validation.id,
        rule_id=validation.rule_id,
        code=validation.code,
        outcome=validation.outcome,
        severity=validation.severity,
        message=validation.message,
        affected_entity_keys=list(validation.affected_entity_keys or []),
        deterministic=True,
    )


def _proposal_out(proposal) -> ProposalSummaryOut:
    return ProposalSummaryOut(
        id=proposal.id,
        baseline_id=proposal.baseline_id,
        summary=proposal.summary,
        status=proposal.status,
        rationale=proposal.rationale,
        created_at=proposal.created_at.isoformat(),
        operations=[_operation_out(op) for op in proposal.operations],
        observation=_observation_out(proposal.observation),
        impacts=[_impact_out(impact) for impact in proposal.impacts],
        validations=[_validation_out(v) for v in proposal.validations],
    )


class InterpretFailureClaimOut(BaseModel):
    entity_key: str | None = None
    field: str | None = None
    claimed_old: object | None = None
    claimed_new: object | None = None
    baseline_value: object | None = None


class InterpretFailureOut(BaseModel):
    """Structured 422 detail when semantic validation blocks before a proposal."""

    code: str
    title: str
    detail: str
    thesis: str
    claim: InterpretFailureClaimOut | None = None
    next_step: str | None = None
    pipeline_trace: list[PipelineStepOut] = Field(default_factory=list)
    structured_grounding: list[GroundingClaimOut] = Field(default_factory=list)
    interpretation_mode: str | None = None
    interpretation_source: str | None = None
    observation_summaries: list[str] = Field(default_factory=list)


def _failure_title(code: str) -> str:
    if code == "OLD_VALUE_MISMATCH":
        return "Semantic validation blocked — claimed baseline state is stale"
    return "Semantic validation blocked — interpretation rejected"


def _failure_thesis(code: str) -> str:
    if code == "OLD_VALUE_MISMATCH":
        return (
            "Baseline is the authority on current state. The interpreter is not trusted "
            "to invent or misstate what System Intent already holds."
        )
    return (
        "System Intent refuses unsafe or inconsistent claims before building a "
        "Change proposal. Baseline stays unchanged."
    )


def _failure_next_step(claim: dict | None) -> str | None:
    if not claim:
        return None
    baseline = claim.get("baseline_value")
    claimed_new = claim.get("claimed_new")
    claimed_old = claim.get("claimed_old")
    field = claim.get("field") or "value"
    short_field = field.split(".")[-1] if isinstance(field, str) else field
    if baseline is not None and claimed_new is not None and baseline == claimed_new:
        return (
            f"CURRENT already has {short_field} = {baseline}. "
            f"Reset the demo volume (docker compose down -v) or pick another artifact "
            f"to replay {claimed_old} → {claimed_new}."
        )
    return (
        "Fix the claimed old-value to match CURRENT, or reset the demo baseline, "
        "then run Interpret & propose again."
    )


def _validation_block_detail(exc: InterpretationError) -> str:
    claim = exc.claim or {}
    lines = [
        "Compared claimed old-values to CURRENT baseline.",
        str(exc),
    ]
    if claim.get("entity_key"):
        field = claim.get("field") or "?"
        lines.append(
            f"Claimed: {claim['entity_key']} · {field} · "
            f"{claim.get('claimed_old')!r} → {claim.get('claimed_new')!r}."
        )
        lines.append(f"Baseline fact: CURRENT has {claim.get('baseline_value')!r}.")
    lines.append("Impact analysis skipped — no Change proposal created.")
    return "\n".join(lines)


def _structured_validation_failure(
    *,
    session: Session,
    artifact,
    baseline,
    interpretation: InterpretationResult,
    exc: InterpretationError,
) -> InterpretFailureOut:
    grounding = build_structured_grounding(session, baseline.id, interpretation)
    entity_types = _entity_type_map(session, baseline.id)
    code = getattr(exc, "code", None) or "INTERPRETATION_ERROR"
    claim = getattr(exc, "claim", None)
    block_detail = _validation_block_detail(exc)
    trace = build_pipeline_trace(
        artifact_modality=artifact.modality,
        artifact_filename=artifact.filename,
        baseline_version=baseline.version,
        interpretation=interpretation,
        blocked_after="interpret",
        blocked_detail=block_detail,
        grounding=grounding,
        entity_types=entity_types,
    )
    claim_out = InterpretFailureClaimOut(**claim) if claim else None
    return InterpretFailureOut(
        code=code,
        title=_failure_title(code),
        detail=str(exc),
        thesis=_failure_thesis(code),
        claim=claim_out,
        next_step=_failure_next_step(claim),
        pipeline_trace=_pipeline_out(trace),
        structured_grounding=_grounding_out(grounding),
        interpretation_mode=interpretation.interpretation_mode,
        interpretation_source=interpretation.interpretation_source,
        observation_summaries=[o.summary for o in interpretation.observations],
    )


def _interpret_artifact(session: Session, artifact) -> InterpretOut:
    baseline = baseline_repo.get_current_baseline(session)
    if baseline is None:
        raise HTTPException(status_code=500, detail="No current baseline")

    service = get_interpretation_service()

    interpretation: InterpretationResult | None = None
    uncertainties: list[UncertaintyOut] = []

    try:
        if artifact.modality == Modality.TEXT.value:
            context = build_text_context(session, baseline.id, baseline.version)
            interpretation = service.interpret_text(
                artifact, context, read_artifact_text(artifact)
            )
        elif artifact.modality == Modality.IMAGE.value:
            context = build_image_context(session, baseline.id, baseline.version)
            interpretation = service.interpret_image(artifact, context)
        else:
            raise HTTPException(
                status_code=422,
                detail=f"Unsupported artifact modality: {artifact.modality}",
            )

        uncertainties = [UncertaintyOut(summary=u) for u in interpretation.uncertainties]
        grounding = build_structured_grounding(session, baseline.id, interpretation)
        entity_types = _entity_type_map(session, baseline.id)

        if not interpretation.operation_drafts:
            observation = persist_observation_only(session, artifact.id, interpretation)
            trace = build_pipeline_trace(
                artifact_modality=artifact.modality,
                artifact_filename=artifact.filename,
                baseline_version=baseline.version,
                interpretation=interpretation,
                observation_only=True,
                grounding=grounding,
                entity_types=entity_types,
            )
            return InterpretOut(
                artifact=_artifact_out(artifact),
                observations=[_observation_out(observation)],
                proposal=None,
                uncertainties=uncertainties,
                interpretation_mode=interpretation.interpretation_mode,
                interpretation_source=interpretation.interpretation_source,
                pipeline_trace=_pipeline_out(trace),
                structured_grounding=_grounding_out(grounding),
            )

        validate_interpretation_result(session, baseline.id, interpretation)
    except InterpretationError as exc:
        detail = str(exc)
        if "API_KEY" in detail or "authentication" in detail.lower():
            raise HTTPException(status_code=503, detail=detail) from exc
        if interpretation is not None and interpretation.operation_drafts:
            failure = _structured_validation_failure(
                session=session,
                artifact=artifact,
                baseline=baseline,
                interpretation=interpretation,
                exc=exc,
            )
            raise HTTPException(
                status_code=422, detail=failure.model_dump(mode="json")
            ) from exc
        raise HTTPException(status_code=422, detail=detail) from exc

    assert interpretation is not None
    grounding = build_structured_grounding(session, baseline.id, interpretation)
    entity_types = _entity_type_map(session, baseline.id)
    proposal = build_proposal_from_interpretation(session, artifact.id, interpretation)
    loaded = proposal_repo.get_proposal(session, proposal.id)
    assert loaded is not None
    trace = build_pipeline_trace(
        artifact_modality=artifact.modality,
        artifact_filename=artifact.filename,
        baseline_version=baseline.version,
        interpretation=interpretation,
        proposal=loaded,
        grounding=grounding,
        entity_types=entity_types,
    )
    return InterpretOut(
        artifact=_artifact_out(artifact),
        observations=[_observation_out(loaded.observation)],
        proposal=_proposal_out(loaded),
        uncertainties=uncertainties,
        interpretation_mode=interpretation.interpretation_mode,
        interpretation_source=interpretation.interpretation_source,
        pipeline_trace=_pipeline_out(trace),
        structured_grounding=_grounding_out(grounding),
    )


@router.get("/api/interpretation/mode", response_model=InterpretationModeOut)
def get_mode() -> InterpretationModeOut:
    mode = get_interpretation_mode()
    display = "live" if mode == "llm" else mode
    return InterpretationModeOut(mode=display)


@router.post("/api/interpretation/mode", response_model=InterpretationModeOut)
def post_mode(body: InterpretationModeIn) -> InterpretationModeOut:
    try:
        mode = set_interpretation_mode(body.mode)
    except InterpretationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    display = "live" if mode == "llm" else mode
    return InterpretationModeOut(mode=display)


@router.get("/api/interpretation/config", response_model=PublicProviderConfig)
def get_config() -> PublicProviderConfig:
    return get_public_config()


@router.post("/api/interpretation/config", response_model=PublicProviderConfig)
def post_config(body: ProviderConfigIn) -> PublicProviderConfig:
    try:
        return set_provider_config(body)
    except ProviderConfigError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/api/artifacts/text", response_model=ArtifactOut)
def post_text_artifact(
    body: TextArtifactIn, session: Session = Depends(get_session)
) -> ArtifactOut:
    artifact = create_text_artifact(session, body.text, body.filename)
    return _artifact_out(artifact)


@router.post("/api/artifacts/image", response_model=ArtifactOut)
async def post_image_artifact(
    file: UploadFile = File(...), session: Session = Depends(get_session)
) -> ArtifactOut:
    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="Empty image upload")
    artifact = create_image_artifact(
        session,
        content,
        filename=file.filename or "upload.png",
        mime_type=file.content_type or "image/png",
    )
    return _artifact_out(artifact)


@router.post("/api/artifacts/{artifact_id}/interpret", response_model=InterpretOut)
def interpret_artifact(
    artifact_id: int, session: Session = Depends(get_session)
) -> InterpretOut:
    artifact = artifact_repo.get_artifact(session, artifact_id)
    if artifact is None:
        raise HTTPException(status_code=404, detail="Artifact not found")
    return _interpret_artifact(session, artifact)


@router.post("/api/inputs/text", response_model=InterpretOut)
def submit_text_input(
    body: TextArtifactIn, session: Session = Depends(get_session)
) -> InterpretOut:
    artifact = create_text_artifact(session, body.text, body.filename)
    return _interpret_artifact(session, artifact)


@router.post("/api/inputs/image", response_model=InterpretOut)
async def submit_image_input(
    file: UploadFile = File(...), session: Session = Depends(get_session)
) -> InterpretOut:
    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="Empty image upload")
    artifact = create_image_artifact(
        session,
        content,
        filename=file.filename or "upload.png",
        mime_type=file.content_type or "image/png",
    )
    return _interpret_artifact(session, artifact)
