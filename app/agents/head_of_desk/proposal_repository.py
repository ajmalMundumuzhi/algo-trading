
from datetime import timedelta, timezone
from decimal import Decimal
from uuid import UUID

from fastapi.encoders import jsonable_encoder
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.agents.head_of_desk.schemas import TradeProposal
from app.models.exchange_account import ExchangeAccount
from app.models.trade_proposal import TradeProposalRecord


PROPOSAL_EXPIRY_MINUTES = 30


class ProposalPersistenceError(Exception):
    pass


def persist_trade_proposal(
    session: Session,
    proposal: TradeProposal,
    exchange_account_id: UUID,
) -> TradeProposalRecord:
    account = session.execute(
        select(ExchangeAccount).where(
            ExchangeAccount.id == exchange_account_id,
            ExchangeAccount.is_active.is_(True),
            ExchangeAccount.environment == "paper",
        )
    ).scalar_one_or_none()

    if account is None:
        raise ProposalPersistenceError(
            "An active paper exchange account is required"
        )

    existing = session.execute(
        select(TradeProposalRecord).where(
            TradeProposalRecord.proposal_id == proposal.proposal_id
        )
    ).scalar_one_or_none()

    if existing is not None:
        raise ProposalPersistenceError(
            f"Proposal {proposal.proposal_id} already exists"
        )

    created_at = proposal.created_at

    if created_at.tzinfo is None:
        created_at = created_at.replace(tzinfo=timezone.utc)

    expires_at = created_at + timedelta(
        minutes=PROPOSAL_EXPIRY_MINUTES
    )

    record = TradeProposalRecord(
        proposal_id=proposal.proposal_id,
        exchange_account_id=exchange_account_id,
        symbol=proposal.symbol,
        timeframe=proposal.timeframe,
        decision=proposal.decision,
        entry_price=(
            Decimal(str(proposal.entry_price))
            if proposal.entry_price is not None
            else None
        ),
        stop_loss=(
            Decimal(str(proposal.stop_loss))
            if proposal.stop_loss is not None
            else None
        ),
        take_profit=(
            Decimal(str(proposal.take_profit))
            if proposal.take_profit is not None
            else None
        ),
        strategy_id=proposal.strategy_id,
        agreement_score=Decimal(str(proposal.agreement_score)),
        supporting_agents=jsonable_encoder(proposal.supporting_agents),
        conflicting_agents=jsonable_encoder(proposal.conflicting_agents),
        reasons=jsonable_encoder(proposal.reasons),
        risks=jsonable_encoder(proposal.risks),
        evidence=jsonable_encoder(proposal.evidence),
        human_approval_required=True,
        approval_status="pending",
        risk_validation_status="pending",
        risk_assessment=None,
        risk_assessed_at=None,
        approved_by=None,
        approved_at=None,
        rejected_by=None,
        rejected_at=None,
        approval_note=None,
        execution_status="pending",
        executed_at=None,
        proposal_created_at=created_at,
        expires_at=expires_at,
    )

    try:
        session.add(record)
        session.commit()
        session.refresh(record)

    except IntegrityError as exc:
        session.rollback()
        raise ProposalPersistenceError(
            "Proposal could not be saved because its ID already exists "
            "or a database constraint was violated"
        ) from exc

    except Exception:
        session.rollback()
        raise

    return record
