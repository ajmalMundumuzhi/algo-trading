from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest
from pydantic import ValidationError

from app.agents.strategy.schemas import (
    Candle,
    SignalDirection,
    StrategyConfig,
)
from app.agents.strategy.strategies.trial_strategy import (
    TrialStrategy,
    calculate_ema,
    calculate_rsi,
)


def make_candles(prices, volumes=None):
    volumes = volumes or [100] * len(prices)
    start = datetime.now(timezone.utc)

    return [
        Candle(
            timestamp=start + timedelta(minutes=index),
            open=Decimal(str(price)),
            high=Decimal(str(price + 1)),
            low=Decimal(str(price - 1)),
            close=Decimal(str(price)),
            volume=Decimal(str(volumes[index])),
        )
        for index, price in enumerate(prices)
    ]


def test_ema_calculation():
    assert calculate_ema([10, 20, 30], 2) == pytest.approx(25.0)


def test_ema_rejects_insufficient_values():
    with pytest.raises(ValueError):
        calculate_ema([10], 2)


def test_rsi_calculation():
    result = calculate_rsi(
        [10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24],
        14,
    )

    assert result == pytest.approx(100)


def test_strategy_returns_hold_with_insufficient_history():
    strategy = TrialStrategy()
    signal = strategy.generate_signal(
        "BTC/USDT",
        make_candles([100, 101, 102]),
    )

    assert signal.direction == SignalDirection.HOLD


def test_strategy_config_rejects_invalid_ema_periods():
    with pytest.raises(ValidationError):
        StrategyConfig(
            strategy_id="invalid",
            fast_ema_period=50,
            slow_ema_period=20,
        )


def test_strategy_config_rejects_invalid_rsi_thresholds():
    with pytest.raises(ValidationError):
        StrategyConfig(
            strategy_id="invalid",
            rsi_buy_threshold=75,
            rsi_sell_threshold=70,
        )


def test_stop_loss_exit_signal():
    strategy = TrialStrategy()

    signal = strategy.generate_exit_signal(
        "BTC/USDT",
        Decimal("97"),
        Decimal("100"),
    )

    assert signal.direction == SignalDirection.SELL
    assert signal.reason == "Stop-loss price reached"


def test_take_profit_exit_signal():
    strategy = TrialStrategy()

    signal = strategy.generate_exit_signal(
        "BTC/USDT",
        Decimal("105"),
        Decimal("100"),
    )

    assert signal.direction == SignalDirection.SELL
    assert signal.reason == "Take-profit price reached"


def test_no_exit_when_price_is_within_limits():
    strategy = TrialStrategy()

    signal = strategy.generate_exit_signal(
        "BTC/USDT",
        Decimal("101"),
        Decimal("100"),
    )

    assert signal.direction == SignalDirection.HOLD


def test_disabled_strategy_returns_hold():
    config = StrategyConfig(
        strategy_id="disabled_trial",
        enabled=False,
    )

    strategy = TrialStrategy(config)
    signal = strategy.generate_signal(
        "BTC/USDT",
        make_candles([100] * 60),
    )

    assert signal.direction == SignalDirection.HOLD
    assert signal.reason == "Strategy is disabled"