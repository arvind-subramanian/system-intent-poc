from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.artifacts import ProposalSummaryOut, _proposal_out
from app.db import get_session
from app.domain.enums import DecisionType, ProposalStatus
from app.repositories import baselines as baseline_repo
from app.repositories import proposals as proposal_repo
from app.services.baseline_service import (
    ProposalDecisionError,
    accept_proposal,
    reject_proposal,
)

router = APIRouter(prefix="/api/proposals", tags=["proposals"])


class DecisionIn(BaseModel):
    decision: DecisionType
    comment: str | None = None


class BaselineMetaOut(BaseModel):
    version: str
    status: str
    created_at: str


class DecisionOut(BaseModel):
    id: int
    proposal_id: int
    decision: str
    comment: str | None
    created_at: str


class DecisionResultOut(BaseModel):
    proposal: ProposalSummaryOut
    decision: DecisionOut
    baseline: BaselineMetaOut | None = None


@router.get("/{proposal_id}", response_model=ProposalSummaryOut)
def get_proposal(
    proposal_id: int, session: Session = Depends(get_session)
) -> ProposalSummaryOut:
    proposal = proposal_repo.get_proposal(session, proposal_id)
    if proposal is None:
        raise HTTPException(status_code=404, detail="Proposal not found")
    return _proposal_out(proposal)


@router.get("", response_model=list[ProposalSummaryOut])
def list_proposals(
    status: str | None = Query(default=None),
    session: Session = Depends(get_session),
) -> list[ProposalSummaryOut]:
    if status is None:
        status = ProposalStatus.AWAITING_REVIEW.value
    proposals = proposal_repo.list_proposals_by_status(session, status)
    return [_proposal_out(p) for p in proposals]


@router.post("/{proposal_id}/decision", response_model=DecisionResultOut)
def decide_proposal(
    proposal_id: int,
    body: DecisionIn,
    session: Session = Depends(get_session),
) -> DecisionResultOut:
    proposal = proposal_repo.get_proposal(session, proposal_id)
    if proposal is None:
        raise HTTPException(status_code=404, detail="Proposal not found")

    try:
        if body.decision == DecisionType.ACCEPT:
            new_baseline = accept_proposal(session, proposal, body.comment)
            baseline_out = BaselineMetaOut(
                version=new_baseline.version,
                status=new_baseline.status,
                created_at=new_baseline.created_at.isoformat(),
            )
        else:
            reject_proposal(session, proposal, body.comment)
            current = baseline_repo.get_current_baseline(session)
            baseline_out = (
                BaselineMetaOut(
                    version=current.version,
                    status=current.status,
                    created_at=current.created_at.isoformat(),
                )
                if current
                else None
            )
    except ProposalDecisionError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc

    loaded = proposal_repo.get_proposal(session, proposal_id)
    assert loaded is not None and loaded.decision is not None
    return DecisionResultOut(
        proposal=_proposal_out(loaded),
        decision=DecisionOut(
            id=loaded.decision.id,
            proposal_id=loaded.decision.proposal_id,
            decision=loaded.decision.decision,
            comment=loaded.decision.comment,
            created_at=loaded.decision.created_at.isoformat(),
        ),
        baseline=baseline_out,
    )
