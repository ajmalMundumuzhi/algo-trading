
from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.agents.risk.risk_service import RiskService
from app.agents.risk.schemas import RiskAssessmentResult
from app.agents.strategy.schemas import StrategySignal
from app.api.dependencies import get_current_user, require_roles
from app.core.database import get_db
from app.execution.order_manager import OrderManager
from app.models.order import Order
from app.models.trade_proposal import TradeProposalRecord
from app.models.user import User, UserRole


router = APIRouter()


class ApprovalDecisionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    note: str | None = Field(default=None, max_length=1000)


class ApprovalDecisionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    proposal_id: str
    symbol: str
    decision: str
    approval_status: str
    risk_validation_status: str
    approved_by: UUID | None
    approved_at: datetime | None
    rejected_by: UUID | None
    rejected_at: datetime | None
    approval_note: str | None


class PendingProposalResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    proposal_id: str
    symbol: str
    timeframe: str
    decision: str
    entry_price: float | None
    stop_loss: float | None
    take_profit: float | None
    strategy_id: str | None
    agreement_score: float
    supporting_agents: list
    conflicting_agents: list
    reasons: list
    risks: list
    human_approval_required: bool
    approval_status: str
    risk_validation_status: str
    risk_assessment: dict | None
    execution_status: str
    proposal_created_at: datetime
    expires_at: datetime


def expire_old_proposals(db: Session) -> None:
    now = datetime.now(timezone.utc)

    db.execute(
        update(TradeProposalRecord)
        .where(
            TradeProposalRecord.approval_status == "pending",
            TradeProposalRecord.expires_at <= now,
        )
        .values(approval_status="expired")
    )

    db.commit()


def get_pending_proposal(
    db: Session,
    proposal_id: str,
) -> TradeProposalRecord:
    proposal = db.execute(
        select(TradeProposalRecord)
        .where(TradeProposalRecord.proposal_id == proposal_id)
        .with_for_update()
    ).scalar_one_or_none()

    if proposal is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Trade proposal not found",
        )

    if proposal.approval_status != "pending":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This proposal already has a human decision",
        )

    if not proposal.human_approval_required:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This proposal is not configured for human approval",
        )

    now = datetime.now(timezone.utc)

    if proposal.expires_at <= now:
        proposal.approval_status = "expired"
        db.commit()

        raise HTTPException(
            status_code=status.HTTP_410_GONE,
            detail="This proposal has expired and cannot be approved",
        )

    return proposal


def save_decision(
    db: Session,
    proposal: TradeProposalRecord,
) -> None:
    try:
        db.commit()
        db.refresh(proposal)
    except Exception:
        db.rollback()
        raise


@router.get(
    "/pending",
    response_model=list[PendingProposalResponse],
)
def get_pending_proposals(
    limit: int = Query(default=50, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[PendingProposalResponse]:
    expire_old_proposals(db)

    proposals = db.execute(
        select(TradeProposalRecord)
        .where(
            TradeProposalRecord.approval_status == "pending",
            TradeProposalRecord.human_approval_required.is_(True),
            TradeProposalRecord.execution_status == "pending",
        )
        .order_by(TradeProposalRecord.proposal_created_at.desc())
        .limit(limit)
    ).scalars().all()

    return [
        PendingProposalResponse.model_validate(proposal)
        for proposal in proposals
    ]


@router.post(
    "/{proposal_id}/approve",
    response_model=ApprovalDecisionResponse,
)
def approve_proposal(
    proposal_id: str,
    request: ApprovalDecisionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(UserRole.ADMIN, UserRole.OPERATOR)
    ),
) -> ApprovalDecisionResponse:
    proposal = get_pending_proposal(db, proposal_id)

    try:
        if proposal.decision not in ("BUY", "SELL"):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Only BUY and SELL proposals can be approved",
            )

        if proposal.execution_status != "pending":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Proposal is not awaiting execution",
            )

        existing_order = db.execute(
            select(Order).where(
                Order.trade_proposal_id == proposal.proposal_id
            )
        ).scalar_one_or_none()

        if existing_order is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="An order already exists for this proposal",
            )

        if not isinstance(proposal.evidence, dict):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Proposal strategy evidence is missing",
            )

        strategy_data = proposal.evidence.get("strategy")

        if not isinstance(strategy_data, dict):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Saved strategy signal is missing",
            )

        signal = StrategySignal.model_validate(strategy_data)

        risk_service = RiskService(session=db)

        risk_result = risk_service.assess_proposal(
            proposal_id=proposal.proposal_id,
            exchange_account_id=proposal.exchange_account_id,
        )

        if risk_result.assessment.status != "approved":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={
                    "message": "Fresh risk assessment rejected this proposal",
                    "reasons": risk_result.assessment.reasons,
                },
            )

        risk_assessment = RiskAssessmentResult.model_validate(
            proposal.risk_assessment
        )

        if risk_assessment.status != "approved":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Persisted risk assessment is not approved",
            )

        now = datetime.now(timezone.utc)

        proposal.approval_status = "approved"
        proposal.approved_by = current_user.id
        proposal.approved_at = now
        proposal.approval_note = request.note
        proposal.execution_status = "executed"
        proposal.executed_at = now

        order_manager = OrderManager(
            session=db,
            exchange_account_id=proposal.exchange_account_id,
        )

        order_manager.process_signal(
            signal=signal,
            proposal=proposal,
            risk_assessment=risk_assessment,
        )

        db.commit()
        db.refresh(proposal)

        return ApprovalDecisionResponse.model_validate(proposal)

    except HTTPException:
        db.rollback()
        raise

    except ValueError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    except PermissionError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(exc),
        ) from exc

    except Exception as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Paper execution failed. No successful approval was recorded.",
        ) from exc


@router.post(
    "/{proposal_id}/reject",
    response_model=ApprovalDecisionResponse,
)
def reject_proposal(
    proposal_id: str,
    request: ApprovalDecisionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(UserRole.ADMIN, UserRole.OPERATOR)
    ),
) -> ApprovalDecisionResponse:
    proposal = get_pending_proposal(db, proposal_id)

    proposal.approval_status = "rejected"
    proposal.rejected_by = current_user.id
    proposal.rejected_at = datetime.now(timezone.utc)
    proposal.approval_note = request.note

    save_decision(db, proposal)

    return ApprovalDecisionResponse.model_validate(proposal)


@router.get(
    "/{proposal_id}",
    response_model=ApprovalDecisionResponse,
)
def get_proposal_decision(
    proposal_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ApprovalDecisionResponse:
    proposal = db.execute(
        select(TradeProposalRecord).where(
            TradeProposalRecord.proposal_id == proposal_id
        )
    ).scalar_one_or_none()

    if proposal is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Trade proposal not found",
        )

    return ApprovalDecisionResponse.model_validate(proposal)
