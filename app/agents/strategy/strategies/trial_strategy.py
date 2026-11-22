
from decimal import Decimal

from app.agents.strategy.interface import BaseStrategy
from app.agents.strategy.schemas import (
    Candle,
    SignalDirection,
    StrategyConfig,
    StrategySignal,
)


def calculate_ema(values: list[float], period: int) -> float:
    if len(values) < period:
        raise ValueError("Insufficient values for EMA")

    multiplier = 2 / (period + 1)
    ema = sum(values[:period]) / period

    for value in values[period:]:
        ema = (value - ema) * multiplier + ema

    return ema


def calculate_rsi(values: list[float], period: int) -> float:
    if len(values) <= period:
        raise ValueError("Insufficient values for RSI")

    gains = []
    losses = []

    for index in range(1, len(values)):
        change = values[index] - values[index - 1]
        gains.append(max(change, 0))
        losses.append(max(-change, 0))

    average_gain = sum(gains[:period]) / period
    average_loss = sum(losses[:period]) / period

    for index in range(period, len(gains)):
        average_gain = (
            average_gain * (period - 1) + gains[index]
        ) / period
        average_loss = (
            average_loss * (period - 1) + losses[index]
        ) / period

    if average_loss == 0:
        return 100.0 if average_gain > 0 else 50.0

    relative_strength = average_gain / average_loss
    return 100 - (100 / (1 + relative_strength))


class TrialStrategy(BaseStrategy):

    def __init__(self):
        super().__init__(
            StrategyConfig(
                strategy_id="trial_ema_rsi",
                fast_ema_period=20,
                slow_ema_period=50,
                rsi_period=14,
                rsi_buy_threshold=65,
                rsi_sell_threshold=70,
                stop_loss_pct=2,
                take_profit_pct=4,
            )
        )

    def generate_signal(
        self,
        symbol: str,
        candles: list[Candle],
    ) -> StrategySignal:
        minimum = max(
            self.config.slow_ema_period,
            self.config.rsi_period + 1,
        )

        if not self.config.enabled:
            return self._hold(symbol, "Strategy is disabled")

        if len(candles) < minimum:
            return self._hold(symbol, "Insufficient candle history")

        closes = [float(candle.close) for candle in candles]

        fast_ema = calculate_ema(
            closes, self.config.fast_ema_period
        )
        slow_ema = calculate_ema(
            closes, self.config.slow_ema_period
        )
        rsi = calculate_rsi(closes, self.config.rsi_period)

        price = Decimal(str(closes[-1]))
        stop_loss = price * (
            Decimal("1") - Decimal(str(self.config.stop_loss_pct / 100))
        )
        take_profit = price * (
            Decimal("1") + Decimal(str(self.config.take_profit_pct / 100))
        )

        metadata = {
            "fast_ema": fast_ema,
            "slow_ema": slow_ema,
            "rsi": rsi,
        }

        if fast_ema > slow_ema and rsi < self.config.rsi_buy_threshold:
            return StrategySignal(
                strategy_id=self.config.strategy_id,
                symbol=symbol,
                direction=SignalDirection.BUY,
                entry=price,
                stop_loss=stop_loss,
                take_profit=take_profit,
                reason="Bullish EMA alignment and RSI entry condition",
                metadata=metadata,
            )

        if fast_ema < slow_ema or rsi >= self.config.rsi_sell_threshold:
            return StrategySignal(
                strategy_id=self.config.strategy_id,
                symbol=symbol,
                direction=SignalDirection.SELL,
                entry=price,
                reason="Bearish EMA alignment or RSI exit condition",
                metadata=metadata,
            )

        return self._hold(
            symbol,
            "No entry or exit condition met",
            metadata,
        )

    def _hold(self, symbol, reason, metadata=None):
        return StrategySignal(
            strategy_id=self.config.strategy_id,
            symbol=symbol,
            direction=SignalDirection.HOLD,
            reason=reason,
            metadata=metadata or {},
        )
