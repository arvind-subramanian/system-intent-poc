from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.db import get_session
from app.domain.models import PromptArtifact
from app.prompting.context_builder import (
    MODE_CURRENT,
    MODE_DELTA,
    SCOPE_SYSTEM,
    SCOPE_SYSTEM_ELEMENT,
)
from app.prompting.freshness import compute_freshness
from app.prompting.service import build_and_persist_prompt

router = APIRouter(prefix="/api/prompts", tags=["prompts"])


class PromptBuildRequest(BaseModel):
    scope_type: str
    scope_entity_key: str | None = None
    prompt_mode: str = MODE_CURRENT
    task_text: str | None = None


class PromptSourceOut(BaseModel):
    source_type: str
    source_key: str
    source_fingerprint: str


class PromptArtifactOut(BaseModel):
    prompt_key: str
    baseline_version: str
    scope_type: str
    scope_entity_key: str | None
    prompt_mode: str
    task_text: str | None
    template_version: str
    builder_version: str
    content: str
    content_hash: str
    freshness: str
    supersedes_prompt_id: int | None
    created_at: str
    sources: list[PromptSourceOut] = Field(default_factory=list)


class PromptListItemOut(BaseModel):
    prompt_key: str
    baseline_version: str
    scope_type: str
    scope_entity_key: str | None
    prompt_mode: str
    freshness: str
    created_at: str


def _artifact_out(session: Session, artifact: PromptArtifact) -> PromptArtifactOut:
    return PromptArtifactOut(
        prompt_key=artifact.prompt_key,
        baseline_version=artifact.baseline_version,
        scope_type=artifact.scope_type,
        scope_entity_key=artifact.scope_entity_key,
        prompt_mode=artifact.prompt_mode,
        task_text=artifact.task_text,
        template_version=artifact.template_version,
        builder_version=artifact.builder_version,
        content=artifact.content,
        content_hash=artifact.content_hash,
        freshness=compute_freshness(session, artifact),
        supersedes_prompt_id=artifact.supersedes_prompt_id,
        created_at=artifact.created_at.isoformat(),
        sources=[
            PromptSourceOut(
                source_type=s.source_type,
                source_key=s.source_key,
                source_fingerprint=s.source_fingerprint,
            )
            for s in artifact.sources
        ],
    )


@router.post("/build", response_model=PromptArtifactOut)
def build_prompt(
    body: PromptBuildRequest, session: Session = Depends(get_session)
) -> PromptArtifactOut:
    if body.scope_type not in {SCOPE_SYSTEM, SCOPE_SYSTEM_ELEMENT}:
        raise HTTPException(status_code=400, detail="Invalid scope_type")
    if body.prompt_mode not in {MODE_CURRENT, MODE_DELTA}:
        raise HTTPException(status_code=400, detail="Invalid prompt_mode")
    try:
        artifact, _freshness = build_and_persist_prompt(
            session,
            scope_type=body.scope_type,
            scope_entity_key=body.scope_entity_key,
            prompt_mode=body.prompt_mode,
            task_text=body.task_text,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    artifact = session.scalar(
        select(PromptArtifact)
        .where(PromptArtifact.id == artifact.id)
        .options(selectinload(PromptArtifact.sources))
    )
    assert artifact is not None
    return _artifact_out(session, artifact)


@router.get("", response_model=list[PromptListItemOut])
def list_prompts(
    scope_type: str | None = None,
    scope_entity_key: str | None = None,
    prompt_mode: str | None = None,
    session: Session = Depends(get_session),
) -> list[PromptListItemOut]:
    stmt = select(PromptArtifact).order_by(PromptArtifact.id.desc())
    if scope_type:
        stmt = stmt.where(PromptArtifact.scope_type == scope_type)
    if scope_entity_key:
        stmt = stmt.where(PromptArtifact.scope_entity_key == scope_entity_key)
    if prompt_mode:
        stmt = stmt.where(PromptArtifact.prompt_mode == prompt_mode)
    artifacts = list(session.scalars(stmt).all())
    return [
        PromptListItemOut(
            prompt_key=a.prompt_key,
            baseline_version=a.baseline_version,
            scope_type=a.scope_type,
            scope_entity_key=a.scope_entity_key,
            prompt_mode=a.prompt_mode,
            freshness=compute_freshness(session, a),
            created_at=a.created_at.isoformat(),
        )
        for a in artifacts
    ]


@router.get("/{prompt_key}", response_model=PromptArtifactOut)
def get_prompt(
    prompt_key: str, session: Session = Depends(get_session)
) -> PromptArtifactOut:
    artifact = session.scalar(
        select(PromptArtifact)
        .where(PromptArtifact.prompt_key == prompt_key)
        .options(selectinload(PromptArtifact.sources))
    )
    if artifact is None:
        raise HTTPException(status_code=404, detail="Prompt not found")
    return _artifact_out(session, artifact)
