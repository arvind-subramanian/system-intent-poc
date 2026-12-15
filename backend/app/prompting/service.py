"""Persist PromptArtifact builds."""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.domain.models import PromptArtifact, PromptSourceRef
from app.prompting.context_builder import build_prompt_context
from app.prompting.fingerprints import aggregate_fingerprint
from app.prompting.freshness import compute_freshness
from app.prompting.renderer import BUILDER_VERSION, TEMPLATE_VERSION, content_hash, render_markdown


def _next_prompt_key(session: Session) -> str:
    count = session.scalar(select(func.count()).select_from(PromptArtifact)) or 0
    return f"PRM-{count + 1:06d}"


def _prior_for_scope(
    session: Session,
    *,
    scope_type: str,
    scope_entity_key: str | None,
    prompt_mode: str,
) -> PromptArtifact | None:
    stmt = (
        select(PromptArtifact)
        .where(
            PromptArtifact.scope_type == scope_type,
            PromptArtifact.prompt_mode == prompt_mode,
        )
        .order_by(PromptArtifact.id.desc())
    )
    if scope_entity_key is None:
        stmt = stmt.where(PromptArtifact.scope_entity_key.is_(None))
    else:
        stmt = stmt.where(PromptArtifact.scope_entity_key == scope_entity_key)
    return session.scalar(stmt)


def build_and_persist_prompt(
    session: Session,
    *,
    scope_type: str,
    scope_entity_key: str | None = None,
    prompt_mode: str,
    task_text: str | None = None,
) -> tuple[PromptArtifact, str]:
    ctx = build_prompt_context(
        session,
        scope_type=scope_type,
        scope_entity_key=scope_entity_key,
        prompt_mode=prompt_mode,
        task_text=task_text,
    )
    content = render_markdown(ctx)
    c_hash = content_hash(content)
    source_refs = ctx.source_fingerprints()
    source_fp = aggregate_fingerprint([fp for _, _, fp in source_refs])

    prior = _prior_for_scope(
        session,
        scope_type=scope_type,
        scope_entity_key=scope_entity_key,
        prompt_mode=prompt_mode,
    )

    artifact = PromptArtifact(
        prompt_key=_next_prompt_key(session),
        baseline_id=ctx.baseline.id,
        baseline_version=ctx.baseline.version,
        scope_type=scope_type,
        scope_entity_key=scope_entity_key,
        prompt_mode=prompt_mode,
        task_text=task_text,
        template_version=TEMPLATE_VERSION,
        builder_version=BUILDER_VERSION,
        content=content,
        content_hash=c_hash,
        source_fingerprint=source_fp,
        supersedes_prompt_id=prior.id if prior else None,
    )
    session.add(artifact)
    session.flush()
    for source_type, source_key, fingerprint in source_refs:
        session.add(
            PromptSourceRef(
                prompt_id=artifact.id,
                source_type=source_type,
                source_key=source_key,
                source_fingerprint=fingerprint,
            )
        )
    session.commit()
    session.refresh(artifact)
    freshness = compute_freshness(session, artifact)
    return artifact, freshness
