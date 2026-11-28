
from decimal import Decimal

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.head_of_desk.proposal_repository import persist_trade_proposal
from app.agents.head_of_desk.schemas import TradeProposal
from app.agents.risk.risk_service import RiskService
from app.agents.strategy.schemas import SignalDirection, StrategySignal
from app.api.routes import proposals as proposal_routes
from app.core.database import engine
from app.models.exchange_account import ExchangeAccount
from app.models.order import Order
from app.models.position import Position
from app.models.risk_settings import RiskSettings
from app.models.trade import Trade
from app.models.trade_proposal import TradeProposalRecord
from app.models.user import User, UserRole


@pytest.fixture
def db_session():
    connection = engine.connect()
    transaction = connection.begin()

    session = Session(
        bind=connection,
        join_transaction_mode="create_savepoint",
        expire_on_commit=False,
    )

    try:
        yield session
    finally:
        session.close()
        transaction.rollback()
        connection.close()


@pytest.fixture
def paper_account(db_session):
    account = ExchangeAccount(
        exchange_name="binance",
        account_name="Real Approval Integration Test",
        environment="paper",
        quote_currency="USDT",
        paper_balance=Decimal("10000"),
        is_active=True,
    )

    db_session.add(account)
    db_session.flush()

    settings = RiskSettings(
        exchange_account_id=account.id,
        risk_per_trade_pct=Decimal("1"),
        max_coin_exposure_pct=Decimal("10"),
        max_account_exposure_pct=Decimal("50"),
        max_open_positions=5,
        max_daily_loss_pct=Decimal("3"),
        max_drawdown_pct=Decimal("10"),
        is_enabled=True,
    )

    db_session.add(settings)
    db_session.commit()

    return account


@pytest.fixture
def reviewer(db_session):
    user = User(
        email="real-approval-integration@example.com",
        password_hash="integration-test-hash",
        full_name="Integration Reviewer",
        role=UserRole.ADMIN,
        is_active=True,
    )

    db_session.add(user)
    db_session.commit()

    return user


def test_real_approval_creates_paper_order(
    db_session,
    paper_account,
    reviewer,
):
    proposal_id = "REAL-PAPER-APPROVAL-001"
    quantity_tolerance = Decimal("0.000000000001")

    signal = StrategySignal(
        strategy_id="trial_strategy",
        symbol="ETH/USDT",
        direction=SignalDirection.BUY,
        entry=Decimal("100"),
        stop_loss=Decimal("89"),
        take_profit=Decimal("122"),
        reason="Real paper approval integration test",
    )

    proposal = TradeProposal(
        proposal_id=proposal_id,
        symbol="ETH/USDT",
        timeframe="1h",
        decision="BUY",
        entry_price=100,
        stop_loss=89,
        take_profit=122,
        strategy_id="trial_strategy",
        agreement_score=75,
        supporting_agents=["technical", "strategy"],
        conflicting_agents=[],
        reasons=["Real paper execution integration test"],
        risks=[],
        evidence={
            "strategy": signal.model_dump(mode="json"),
        },
    )

    persist_trade_proposal(
        session=db_session,
        proposal=proposal,
        exchange_account_id=paper_account.id,
    )

    saved_before = db_session.execute(
        select(TradeProposalRecord).where(
            TradeProposalRecord.proposal_id == proposal_id
        )
    ).scalar_one()

    assert saved_before.approval_status == "pending"
    assert saved_before.execution_status == "pending"

    risk_result = RiskService(
        session=db_session,
    ).assess_proposal(
        proposal_id=proposal_id,
        exchange_account_id=paper_account.id,
    )

    assert risk_result.assessment.status == "approved"
    assert risk_result.assessment.quantity > 0

    result = proposal_routes.approve_proposal(
        proposal_id=proposal_id,
        request=proposal_routes.ApprovalDecisionRequest(
            note="Approved by real paper integration test",
        ),
        db=db_session,
        current_user=reviewer,
    )

    saved_after = db_session.execute(
        select(TradeProposalRecord).where(
            TradeProposalRecord.proposal_id == proposal_id
        )
    ).scalar_one()

    orders = db_session.execute(
        select(Order).where(
            Order.trade_proposal_id == proposal_id
        )
    ).scalars().all()

    positions = db_session.execute(
        select(Position).where(
            Position.exchange_account_id == paper_account.id,
            Position.symbol == "ETH/USDT",
        )
    ).scalars().all()

    trades = db_session.execute(
        select(Trade).where(
            Trade.exchange_account_id == paper_account.id,
            Trade.symbol == "ETH/USDT",
        )
    ).scalars().all()

    account = db_session.get(
        ExchangeAccount,
        paper_account.id,
    )

    assert result.approval_status == "approved"
    assert saved_after.approval_status == "approved"
    assert saved_after.risk_validation_status == "approved"
    assert saved_after.execution_status == "executed"
    assert saved_after.approved_by == reviewer.id
    assert saved_after.executed_at is not None

    assert len(orders) == 1
    assert orders[0].trade_proposal_id == proposal_id
    assert orders[0].side == "BUY"
    assert orders[0].status == "filled"
    assert orders[0].symbol == "ETH/USDT"

    assert abs(
        orders[0].quantity - risk_result.assessment.quantity
    ) <= quantity_tolerance

    assert len(positions) == 1
    assert abs(
        positions[0].quantity - orders[0].quantity
    ) <= quantity_tolerance

    assert len(trades) == 1
    assert trades[0].side == "BUY"
    assert abs(
        trades[0].quantity - orders[0].quantity
    ) <= quantity_tolerance

    assert account is not None
    assert account.paper_balance < Decimal("10000")
