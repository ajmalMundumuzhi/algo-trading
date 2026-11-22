from decimal import Decimal

from app.agents.strategy.schemas import StrategySignal, SignalDirection
from app.execution import PaperExecutor


def test_paper_executor_buys_and_updates_balance():
    executor = PaperExecutor(initial_balance=Decimal("10000"))

    signal = StrategySignal(
        strategy_id="trial_ema_rsi",
        symbol="BTC/USDT",
        direction=SignalDirection.BUY,
        entry=Decimal("100"),
        stop_loss=Decimal("98"),
        take_profit=Decimal("104"),
        reason="Test buy"
    )

    executor.execute(signal, Decimal("0.1"))

    assert executor.balance == Decimal("9990")
    assert "BTC/USDT" in executor.positions


def test_paper_executor_sells_existing_position():
    executor = PaperExecutor(initial_balance=Decimal("10000"))

    buy_signal = StrategySignal(
        strategy_id="trial_ema_rsi",
        symbol="BTC/USDT",
        direction=SignalDirection.BUY,
        entry=Decimal("100"),
        stop_loss=Decimal("98"),
        take_profit=Decimal("104"),
        reason="Test buy"
    )

    sell_signal = StrategySignal(
        strategy_id="trial_ema_rsi",
        symbol="BTC/USDT",
        direction=SignalDirection.SELL,
        entry=Decimal("110"),
        reason="Test sell"
    )

    executor.execute(buy_signal, Decimal("0.1"))
    executor.execute(sell_signal, Decimal("0.1"))

    assert executor.balance == Decimal("10001")