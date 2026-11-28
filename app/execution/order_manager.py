
from decimal import Decimal
from uuid import UUID

from sqlalchemy.orm import Session

from app.agents.risk.schemas import RiskAssessmentResult
from app.agents.strategy.schemas import StrategySignal
from app.execution.approval_gate import get_approved_quantity
from app.execution.paper_executor import PaperExecutor


class OrderManager:
    def __init__(
        self,
        session: Session,
        exchange_account_id: UUID,
        fee_rate: Decimal = Decimal("0.001"),
    ):
        self.executor = PaperExecutor(
            session=session,
            exchange_account_id=exchange_account_id,
            fee_rate=fee_rate,
        )

    def process_signal(
        self,
        signal: StrategySignal,
        proposal,
        risk_assessment: RiskAssessmentResult,
    ) -> dict:
        quantity = get_approved_quantity(
            proposal=proposal,
            risk_assessment=risk_assessment,
        )

        signal_direction = getattr(
            signal.direction,
            "value",
            signal.direction,
        )

        if signal.symbol != proposal.symbol:
            raise PermissionError(
                "Strategy signal symbol does not match approved proposal"
            )

        if signal_direction != proposal.decision:
            raise PermissionError(
                "Strategy signal direction does not match approved proposal"
            )

        if signal.entry != Decimal(str(proposal.entry_price)):
            raise PermissionError(
                "Strategy signal entry does not match approved proposal"
            )

        if signal.stop_loss != Decimal(str(proposal.stop_loss)):
            raise PermissionError(
                "Strategy signal stop-loss does not match approved proposal"
            )

        if signal.take_profit != Decimal(str(proposal.take_profit)):
            raise PermissionError(
                "Strategy signal take-profit does not match approved proposal"
            )

        return self.executor.execute(
            signal=signal,
            quantity=quantity,
            trade_proposal_id=proposal.proposal_id,
        )
