from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.domain.enums import ProposalStatus
from app.domain.models import ChangeProposal, SourceArtifact


def get_artifact(session: Session, artifact_id: int) -> SourceArtifact | None:
    return session.get(SourceArtifact, artifact_id)


def _proposal_options():
    return (
        selectinload(ChangeProposal.operations),
        selectinload(ChangeProposal.observation),
        selectinload(ChangeProposal.decision),
        selectinload(ChangeProposal.impacts),
        selectinload(ChangeProposal.validations),
    )


def get_proposal(session: Session, proposal_id: int) -> ChangeProposal | None:
    return session.scalar(
        select(ChangeProposal)
        .where(ChangeProposal.id == proposal_id)
        .options(*_proposal_options())
    )


def list_proposals_by_status(
    session: Session, status: str
) -> list[ChangeProposal]:
    return list(
        session.scalars(
            select(ChangeProposal)
            .where(ChangeProposal.status == status)
            .options(*_proposal_options())
            .order_by(ChangeProposal.created_at.desc())
        ).all()
    )


def get_latest_awaiting_review(session: Session) -> ChangeProposal | None:
    proposals = list_proposals_by_status(session, ProposalStatus.AWAITING_REVIEW.value)
    return proposals[0] if proposals else None
