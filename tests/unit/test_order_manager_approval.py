
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import Mock
from uuid import uuid4

import pytest

from app.agents.risk.schemas import RiskAssessmentResult
from app.agents.strategy.schemas import StrategySignal
from app.execution.order_manager import OrderManager


@pytest.fixture
def order_manager():
    manager = OrderManager(
        session=None,
        exchange_account_id=uuid4(),
    )
    manager.executor = Mock()
    manager.executor.execute.return_value = {
        "status": "filled",
        "message": "Paper order executed",
    }
    return manager


@pytest.fixture
def approved_proposal():
    return SimpleNamespace(
        proposal_id="proposal-001",
        symbol="ETH/USDT",
        decision="BUY",
        entry_price=100.0,
        stop_loss=89.0,
        take_profit=122.0,
        human_approval_required=True,
        approval_status="approved",
        risk_validation_status="approved",
    )


@pytest.fixture
def approved_risk_assessment():
    return RiskAssessmentResult(
        status="approved",
        symbol="ETH/USDT",
        direction="BUY",
        quantity=Decimal("9.09"),
        position_value=Decimal("909"),
    )


@pytest.fixture
def strategy_signal():
    return StrategySignal(
        strategy_id="trial_strategy",
        symbol="ETH/USDT",
        direction="BUY",
        entry=Decimal("100"),
        stop_loss=Decimal("89"),
        take_profit=Decimal("122"),
        reason="Test signal",
    )


def test_approved_trade_reaches_paper_executor(
    order_manager,
    approved_proposal,
    approved_risk_assessment,
    strategy_signal,
):
    result = order_manager.process_signal(
        signal=strategy_signal,
        proposal=approved_proposal,
        risk_assessment=approved_risk_assessment,
    )

    assert result["status"] == "filled"

    order_manager.executor.execute.assert_called_once_with(
        signal=strategy_signal,
        quantity=Decimal("9.09"),
        trade_proposal_id="proposal-001",
    )


def test_pending_approval_never_reaches_executor(
    order_manager,
    approved_proposal,
    approved_risk_assessment,
    strategy_signal,
):
    approved_proposal.approval_status = "pending"

    with pytest.raises(PermissionError):
        order_manager.process_signal(
            signal=strategy_signal,
            proposal=approved_proposal,
            risk_assessment=approved_risk_assessment,
        )

    order_manager.executor.execute.assert_not_called()


def test_rejected_risk_never_reaches_executor(
    order_manager,
    approved_proposal,
    approved_risk_assessment,
    strategy_signal,
):
    approved_risk_assessment.status = "rejected"

    with pytest.raises(PermissionError):
        order_manager.process_signal(
            signal=strategy_signal,
            proposal=approved_proposal,
            risk_assessment=approved_risk_assessment,
        )

    order_manager.executor.execute.assert_not_called()


def test_mismatched_signal_never_reaches_executor(
    order_manager,
    approved_proposal,
    approved_risk_assessment,
    strategy_signal,
):
    strategy_signal.entry = Decimal("101")

    with pytest.raises(PermissionError):
        order_manager.process_signal(
            signal=strategy_signal,
            proposal=approved_proposal,
            risk_assessment=approved_risk_assessment,
        )

    order_manager.executor.execute.assert_not_called()
