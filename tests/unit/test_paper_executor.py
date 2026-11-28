
from decimal import Decimal

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import engine
from app.agents.strategy.schemas import SignalDirection, StrategySignal
from app.execution.paper_executor import PaperExecutor
from app.models.exchange_account import ExchangeAccount
from app.models.order import Order
from app.models.position import Position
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
        account_name="Paper Test Account",
        environment="paper",
        quote_currency="USDT",
        paper_balance=Decimal("10000"),
        is_active=True,
    )

    db_session.add(account)
    db_session.flush()
    db_session.commit()

    return account


def create_signal(direction, price, reason):
    return StrategySignal(
        strategy_id="trial_ema_rsi",
        symbol="BTC/USDT",
        direction=direction,
        entry=Decimal(str(price)),
        stop_loss=Decimal("98") if direction == SignalDirection.BUY else None,
        take_profit=Decimal("104") if direction == SignalDirection.BUY else None,
        reason=reason,
    )


def test_paper_executor_buys_and_updates_balance(
    db_session,
    paper_account,
):
    executor = PaperExecutor(
        session=db_session,
        exchange_account_id=paper_account.id,
    )

    signal = create_signal(
        SignalDirection.BUY,
        "100",
        "Test buy",
    )

    result = executor.execute(signal, Decimal("0.1"))

    account = db_session.get(ExchangeAccount, paper_account.id)

    position = db_session.execute(
        select(Position).where(
            Position.exchange_account_id == paper_account.id,
            Position.symbol == "BTC/USDT",
        )
    ).scalar_one()

    order = db_session.execute(
        select(Order).where(
            Order.exchange_account_id == paper_account.id
        )
    ).scalar_one()

    trade = db_session.execute(
        select(Trade).where(
            Trade.exchange_account_id == paper_account.id
        )
    ).scalar_one()

    assert result["status"] == "executed"
    assert account.paper_balance == Decimal("9989.99000000")
    assert position.quantity == Decimal("0.100000000000")
    assert position.average_entry_price == Decimal("100")
    assert position.remaining_entry_fee == Decimal("0.01")
    assert order.side == "BUY"
    assert order.status == "filled"
    assert trade.side == "BUY"
    assert trade.fee_amount == Decimal("0.01")


def test_paper_executor_sells_existing_position(
    db_session,
    paper_account,
):
    executor = PaperExecutor(
        session=db_session,
        exchange_account_id=paper_account.id,
    )

    buy_signal = create_signal(
        SignalDirection.BUY,
        "100",
        "Test buy",
    )

    sell_signal = create_signal(
        SignalDirection.SELL,
        "110",
        "Test sell",
    )

    executor.execute(buy_signal, Decimal("0.1"))
    result = executor.execute(sell_signal, Decimal("0.1"))

    account = db_session.get(ExchangeAccount, paper_account.id)

    position = db_session.execute(
        select(Position).where(
            Position.exchange_account_id == paper_account.id,
            Position.symbol == "BTC/USDT",
        )
    ).scalar_one_or_none()

    sell_trade = db_session.execute(
        select(Trade).where(
            Trade.exchange_account_id == paper_account.id,
            Trade.side == "SELL",
        )
    ).scalar_one()

    assert result["status"] == "executed"
    assert account.paper_balance == Decimal("10000.97900000")
    assert position is None
    assert sell_trade.realized_pnl == Decimal("0.979")
    assert sell_trade.fee_amount == Decimal("0.011")


def test_paper_executor_partial_sell_preserves_position_and_entry_fee(
    db_session,
    paper_account,
):
    executor = PaperExecutor(
        session=db_session,
        exchange_account_id=paper_account.id,
    )

    executor.execute(
        create_signal(SignalDirection.BUY, "100", "Test buy"),
        Decimal("0.2"),
    )

    result = executor.execute(
        create_signal(SignalDirection.SELL, "110", "Partial sell"),
        Decimal("0.1"),
    )

    position = db_session.execute(
        select(Position).where(
            Position.exchange_account_id == paper_account.id,
            Position.symbol == "BTC/USDT",
        )
    ).scalar_one()

    assert result["realized_pnl"] == Decimal("0.979")
    assert position.quantity == Decimal("0.1")
    assert position.remaining_entry_fee == Decimal("0.01")


def test_paper_executor_rejects_insufficient_balance(
    db_session,
    paper_account,
):
    paper_account.paper_balance = Decimal("1")
    db_session.flush()
    db_session.commit()

    executor = PaperExecutor(
        session=db_session,
        exchange_account_id=paper_account.id,
    )

    signal = create_signal(
        SignalDirection.BUY,
        "100",
        "Insufficient balance test",
    )

    with pytest.raises(
        ValueError,
        match="Insufficient paper account balance",
    ):
        executor.execute(signal, Decimal("0.1"))

    account = db_session.get(ExchangeAccount, paper_account.id)

    positions = db_session.execute(
        select(Position).where(
            Position.exchange_account_id == paper_account.id
        )
    ).scalars().all()

    orders = db_session.execute(
        select(Order).where(
            Order.exchange_account_id == paper_account.id
        )
    ).scalars().all()

    assert account is not None
    assert account.paper_balance == Decimal("1")
    assert positions == []
    assert orders == []


def test_paper_executor_rejects_sell_without_position(
    db_session,
    paper_account,
):
    executor = PaperExecutor(
        session=db_session,
        exchange_account_id=paper_account.id,
    )

    signal = create_signal(
        SignalDirection.SELL,
        "110",
        "Sell without position",
    )

    with pytest.raises(
        ValueError,
        match="No open position available to sell",
    ):
        executor.execute(signal, Decimal("0.1"))

    orders = db_session.execute(
        select(Order).where(
            Order.exchange_account_id == paper_account.id
        )
    ).scalars().all()

    assert orders == []
