from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship
from sqlalchemy.types import JSON


class Base(DeclarativeBase):
    pass


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class SystemIntentBaseline(Base):
    __tablename__ = "system_intent_baselines"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    version: Mapped[str] = mapped_column(String(64), nullable=False)
    parent_baseline_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("system_intent_baselines.id"), nullable=True
    )
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    entities: Mapped[list["IntentEntity"]] = relationship(back_populates="baseline")
    relations: Mapped[list["IntentRelation"]] = relationship(back_populates="baseline")


class IntentEntity(Base):
    __tablename__ = "intent_entities"
    __table_args__ = (UniqueConstraint("baseline_id", "entity_key"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    entity_key: Mapped[str] = mapped_column(String(128), nullable=False)
    baseline_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("system_intent_baselines.id"), nullable=False
    )
    entity_type: Mapped[str] = mapped_column(String(64), nullable=False)
    title: Mapped[str] = mapped_column(String(512), nullable=False)
    canonical_text: Mapped[str] = mapped_column(Text, nullable=False)
    attributes: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    status: Mapped[str] = mapped_column(String(32), nullable=False)

    baseline: Mapped[SystemIntentBaseline] = relationship(back_populates="entities")


class IntentRelation(Base):
    __tablename__ = "intent_relations"
    __table_args__ = (UniqueConstraint("baseline_id", "relation_key"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    relation_key: Mapped[str] = mapped_column(String(256), nullable=False)
    baseline_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("system_intent_baselines.id"), nullable=False
    )
    source_entity_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("intent_entities.id"), nullable=False
    )
    relation_type: Mapped[str] = mapped_column(String(64), nullable=False)
    target_entity_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("intent_entities.id"), nullable=False
    )
    rationale: Mapped[str | None] = mapped_column(Text, nullable=True)

    baseline: Mapped[SystemIntentBaseline] = relationship(back_populates="relations")
    source_entity: Mapped[IntentEntity] = relationship(
        foreign_keys=[source_entity_id]
    )
    target_entity: Mapped[IntentEntity] = relationship(
        foreign_keys=[target_entity_id]
    )


class SourceArtifact(Base):
    __tablename__ = "source_artifacts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    modality: Mapped[str] = mapped_column(String(32), nullable=False)
    filename: Mapped[str] = mapped_column(String(512), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(128), nullable=False)
    storage_path: Mapped[str] = mapped_column(String(1024), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    observations: Mapped[list["Observation"]] = relationship(back_populates="artifact")


class Observation(Base):
    __tablename__ = "observations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    artifact_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("source_artifacts.id"), nullable=False
    )
    observation_type: Mapped[str] = mapped_column(String(64), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    structured_payload: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    confidence: Mapped[float] = mapped_column(Float, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    artifact: Mapped[SourceArtifact] = relationship(back_populates="observations")
    proposal: Mapped["ChangeProposal | None"] = relationship(
        back_populates="observation", uselist=False
    )


class ChangeProposal(Base):
    __tablename__ = "change_proposals"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    baseline_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("system_intent_baselines.id"), nullable=False
    )
    observation_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("observations.id"), nullable=False
    )
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    rationale: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    observation: Mapped[Observation] = relationship(back_populates="proposal")
    operations: Mapped[list["ChangeOperation"]] = relationship(
        back_populates="proposal", order_by="ChangeOperation.sequence"
    )
    impacts: Mapped[list["Impact"]] = relationship(
        back_populates="proposal", order_by="Impact.id"
    )
    validations: Mapped[list["ValidationResult"]] = relationship(
        back_populates="proposal", order_by="ValidationResult.id"
    )
    decision: Mapped["Decision | None"] = relationship(
        back_populates="proposal", uselist=False
    )


class ChangeOperation(Base):
    __tablename__ = "change_operations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    proposal_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("change_proposals.id"), nullable=False
    )
    sequence: Mapped[int] = mapped_column(Integer, nullable=False)
    operation_type: Mapped[str] = mapped_column(String(64), nullable=False)
    origin: Mapped[str] = mapped_column(String(64), nullable=False)
    target_entity_key: Mapped[str | None] = mapped_column(String(128), nullable=True)
    payload: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    rationale: Mapped[str | None] = mapped_column(Text, nullable=True)

    proposal: Mapped[ChangeProposal] = relationship(back_populates="operations")


class Impact(Base):
    __tablename__ = "impacts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    proposal_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("change_proposals.id"), nullable=False
    )
    source_entity_key: Mapped[str] = mapped_column(String(128), nullable=False)
    affected_entity_key: Mapped[str] = mapped_column(String(128), nullable=False)
    impact_type: Mapped[str] = mapped_column(String(64), nullable=False)
    reasoning_path: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    deterministic: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    proposal: Mapped[ChangeProposal] = relationship(back_populates="impacts")


class ValidationResult(Base):
    __tablename__ = "validation_results"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    proposal_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("change_proposals.id"), nullable=False
    )
    rule_id: Mapped[str] = mapped_column(String(64), nullable=False)
    code: Mapped[str] = mapped_column(String(128), nullable=False)
    outcome: Mapped[str] = mapped_column(String(32), nullable=False)
    severity: Mapped[str] = mapped_column(String(32), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    affected_entity_keys: Mapped[list] = mapped_column(JSON, nullable=False, default=list)

    proposal: Mapped[ChangeProposal] = relationship(back_populates="validations")


class Decision(Base):
    __tablename__ = "decisions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    proposal_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("change_proposals.id"), nullable=False, unique=True
    )
    decision: Mapped[str] = mapped_column(String(32), nullable=False)
    comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    proposal: Mapped[ChangeProposal] = relationship(back_populates="decision")


class PromptArtifact(Base):
    __tablename__ = "prompt_artifacts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    prompt_key: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    baseline_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("system_intent_baselines.id"), nullable=False
    )
    baseline_version: Mapped[str] = mapped_column(String(64), nullable=False)
    scope_type: Mapped[str] = mapped_column(String(32), nullable=False)
    scope_entity_key: Mapped[str | None] = mapped_column(String(128), nullable=True)
    prompt_mode: Mapped[str] = mapped_column(String(32), nullable=False)
    task_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    template_version: Mapped[str] = mapped_column(String(64), nullable=False)
    builder_version: Mapped[str] = mapped_column(String(64), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    source_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    supersedes_prompt_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("prompt_artifacts.id"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    sources: Mapped[list["PromptSourceRef"]] = relationship(
        back_populates="prompt", cascade="all, delete-orphan"
    )


class PromptSourceRef(Base):
    __tablename__ = "prompt_source_refs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    prompt_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("prompt_artifacts.id"), nullable=False
    )
    source_type: Mapped[str] = mapped_column(String(32), nullable=False)
    source_key: Mapped[str] = mapped_column(String(256), nullable=False)
    source_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)

    prompt: Mapped[PromptArtifact] = relationship(back_populates="sources")
