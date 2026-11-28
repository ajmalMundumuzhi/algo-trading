
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.head_of_desk.schemas import TradeProposal
from app.agents.risk.portfolio_provider import (
    PortfolioRiskSnapshot,
    build_portfolio_risk_snapshot,
)
from app.agents.risk.risk_engine import RiskEngine
from app.agents.risk.schemas import RiskAssessmentResult
from app.models.trade_proposal import TradeProposalRecord


@dataclass(frozen=True)
class RiskServiceResult:
    snapshot: PortfolioRiskSnapshot
    assessment: RiskAssessmentResult


class RiskService:
    def __init__(
        self,
        session: Session,
        risk_engine: RiskEngine | None = None,
    ):
        self.session = session
        self.risk_engine = risk_engine or RiskEngine()

    def assess_trade(
        self,
        exchange_account_id: UUID,
        symbol: str,
        direction: str,
        entry_price: Decimal,
        stop_loss: Decimal,
        take_profit: Decimal | None = None,
        now: datetime | None = None,
    ) -> RiskServiceResult:
        snapshot = build_portfolio_risk_snapshot(
            session=self.session,
            exchange_account_id=exchange_account_id,
            symbol=symbol,
            direction=direction,
            entry_price=entry_price,
            stop_loss=stop_loss,
            take_profit=take_profit,
            now=now,
        )

        assessment = self.risk_engine.evaluate(snapshot.request)

        return RiskServiceResult(
            snapshot=snapshot,
            assessment=assessment,
        )

    def assess_proposal(
        self,
        proposal_id: str,
        exchange_account_id: UUID,
        now: datetime | None = None,
    ) -> RiskServiceResult:
        proposal = self.session.execute(
            select(TradeProposalRecord)
            .where(TradeProposalRecord.proposal_id == proposal_id)
            .with_for_update()
        ).scalar_one_or_none()

        if proposal is None:
            raise ValueError("Trade proposal was not found")

        if proposal.approval_status != "pending":
            raise ValueError(
                "Only proposals awaiting human approval can be assessed"
            )

        if proposal.decision not in ("BUY", "SELL"):
            raise ValueError("Only BUY and SELL proposals can be risk assessed")

        if (
            proposal.entry_price is None
            or proposal.stop_loss is None
        ):
            raise ValueError(
                "Proposal is missing required entry or stop-loss prices"
            )

        result = self.assess_trade(
            exchange_account_id=exchange_account_id,
            symbol=proposal.symbol,
            direction=proposal.decision,
            entry_price=Decimal(str(proposal.entry_price)),
            stop_loss=Decimal(str(proposal.stop_loss)),
            take_profit=(
                Decimal(str(proposal.take_profit))
                if proposal.take_profit is not None
                else None
            ),
            now=now,
        )

        assessed_at = now or datetime.now(timezone.utc)

        if assessed_at.tzinfo is None:
            assessed_at = assessed_at.replace(tzinfo=timezone.utc)

        proposal.risk_validation_status = (
            "approved"
            if result.assessment.status == "approved"
            else "rejected"
        )
        proposal.risk_assessment = result.assessment.model_dump(mode="json")
        proposal.risk_assessed_at = assessed_at

        try:
            self.session.commit()
            self.session.refresh(proposal)
        except Exception:
            self.session.rollback()
            raise

        return result
