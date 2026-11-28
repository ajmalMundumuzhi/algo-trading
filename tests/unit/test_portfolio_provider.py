
from datetime import datetime, timezone
from decimal import Decimal
from uuid import uuid4

import pytest
from sqlalchemy.orm import Session

from app.agents.risk.portfolio_provider import (
    build_portfolio_risk_snapshot,
)
from app.core.database import engine
from app.models.exchange_account import ExchangeAccount
from app.models.order import Order
from app.models.position import Position
from app.models.risk_settings import RiskSettings
from app.models.trade import Trade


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
        account_name="Portfolio Test Account",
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


def test_builds_snapshot_for_empty_account(
    db_session,
    paper_account,
):
    snapshot = build_portfolio_risk_snapshot(
        session=db_session,
        exchange_account_id=paper_account.id,
        symbol="BTC/USDT",
        direction="BUY",
        entry_price=Decimal("100"),
        stop_loss=Decimal("98"),
        take_profit=Decimal("105"),
    )

    assert snapshot.initial_capital == Decimal("10000")
    assert snapshot.estimated_equity == Decimal("10000")
    assert snapshot.daily_realized_pnl == Decimal("0")
    assert snapshot.request.account_balance == Decimal("10000")
    assert snapshot.request.daily_loss_pct == Decimal("0")
    assert snapshot.request.drawdown_pct == Decimal("0")
    assert snapshot.request.open_positions == []
    assert snapshot.drawdown_method == "realized_pnl_only"



def test_includes_open_position_exposure(
    db_session,
    paper_account,
):
    paper_account.paper_balance = Decimal("4995")

    position = Position(
        exchange_account_id=paper_account.id,
        symbol="BTC/USDT",
        quantity=Decimal("0.1"),
        average_entry_price=Decimal("50000"),
        remaining_entry_fee=Decimal("5"),
    )

    db_session.add(position)
    db_session.commit()

    snapshot = build_portfolio_risk_snapshot(
        session=db_session,
        exchange_account_id=paper_account.id,
        symbol="ETH/USDT",
        direction="BUY",
        entry_price=Decimal("100"),
        stop_loss=Decimal("98"),
    )

    assert snapshot.initial_capital == Decimal("10000")
    assert snapshot.estimated_equity == Decimal("9995")
    assert len(snapshot.request.open_positions) == 1
    assert snapshot.request.open_positions[0].symbol == "BTC/USDT"
    assert (
        snapshot.request.open_positions[0].exposure_value
        == Decimal("5000")
    )


def test_calculates_daily_loss_and_realized_drawdown(
    db_session,
    paper_account,
):
    now = datetime(2026, 11, 23, 12, 0, tzinfo=timezone.utc)

    order = Order(
        exchange_account_id=paper_account.id,
        symbol="BTC/USDT",
        side="SELL",
        order_type="market",
        status="filled",
        quantity=Decimal("1"),
        price=Decimal("100"),
        quote_amount=Decimal("100"),
        strategy_id="portfolio-test",
        reason="Test realized loss",
        executed_at=now,
    )

    db_session.add(order)
    db_session.flush()

    trade = Trade(
        order_id=order.id,
        exchange_account_id=paper_account.id,
        symbol="BTC/USDT",
        side="SELL",
        quantity=Decimal("1"),
        price=Decimal("100"),
        quote_amount=Decimal("100"),
        fee_amount=Decimal("0"),
        fee_currency="USDT",
        realized_pnl=Decimal("-100"),
        executed_at=now,
    )

    db_session.add(trade)
    paper_account.paper_balance = Decimal("9900")
    db_session.commit()

    snapshot = build_portfolio_risk_snapshot(
        session=db_session,
        exchange_account_id=paper_account.id,
        symbol="ETH/USDT",
        direction="BUY",
        entry_price=Decimal("100"),
        stop_loss=Decimal("98"),
        now=now,
    )

    assert snapshot.initial_capital == Decimal("10000")
    assert snapshot.daily_realized_pnl == Decimal("-100")
    assert snapshot.cumulative_realized_pnl == Decimal("-100")
    assert snapshot.request.daily_loss_pct == Decimal("1")
    assert snapshot.realized_drawdown_pct == Decimal("1")
    assert snapshot.request.drawdown_pct == Decimal("1")


def test_rejects_inactive_account(
    db_session,
    paper_account,
):
    paper_account.is_active = False
    db_session.commit()

    with pytest.raises(ValueError, match="inactive"):
        build_portfolio_risk_snapshot(
            session=db_session,
            exchange_account_id=paper_account.id,
            symbol="BTC/USDT",
            direction="BUY",
            entry_price=Decimal("100"),
            stop_loss=Decimal("98"),
        )


def test_rejects_account_without_risk_settings(db_session):
    account = ExchangeAccount(
        exchange_name="binance",
        account_name="Missing Risk Settings",
        environment="paper",
        paper_balance=Decimal("10000"),
        is_active=True,
    )

    db_session.add(account)
    db_session.commit()

    with pytest.raises(ValueError, match="Risk settings"):
        build_portfolio_risk_snapshot(
            session=db_session,
            exchange_account_id=account.id,
            symbol="BTC/USDT",
            direction="BUY",
            entry_price=Decimal("100"),
            stop_loss=Decimal("98"),
        )


def test_rejects_live_account(db_session):
    account = ExchangeAccount(
        exchange_name="binance",
        account_name="Live Test Account",
        environment="live",
        paper_balance=Decimal("10000"),
        is_active=True,
    )

    db_session.add(account)
    db_session.flush()

    settings = RiskSettings(
        exchange_account_id=account.id,
        is_enabled=True,
    )

    db_session.add(settings)
    db_session.commit()

    with pytest.raises(ValueError, match="paper accounts"):
        build_portfolio_risk_snapshot(
            session=db_session,
            exchange_account_id=account.id,
            symbol="BTC/USDT",
            direction="BUY",
            entry_price=Decimal("100"),
            stop_loss=Decimal("98"),
        )
