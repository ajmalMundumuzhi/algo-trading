from decimal import Decimal

from app.agents.strategy.interface import BaseStrategy
from app.agents.strategy.schemas import (
    Candle,
    SignalDirection,
    StrategyConfig,
    StrategySignal,
)


def calculate_ema(values: list[float], period: int) -> float:
    if period < 1 or len(values) < period:
        raise ValueError("Insufficient values for EMA")

    multiplier = 2 / (period + 1)
    ema = sum(values[:period]) / period

    for value in values[period:]:
        ema = (value - ema) * multiplier + ema

    return ema


def calculate_rsi(values: list[float], period: int) -> float:
    if period < 1 or len(values) <= period:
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
    def __init__(self, config: StrategyConfig | None = None):
        super().__init__(
            config or StrategyConfig(strategy_id="trial_ema_rsi")
        )

    def generate_signal(
        self,
        symbol: str,
        candles: list[Candle],
    ) -> StrategySignal:
        if not self.config.enabled:
            return self._hold(symbol, "Strategy is disabled")

        minimum = max(
            self.config.slow_ema_period + 1,
            self.config.rsi_period + 1,
            self.config.volume_period + 1
            if self.config.require_volume_confirmation
            else 0,
        )

        if len(candles) < minimum:
            return self._hold(symbol, "Insufficient candle history")

        closes = [float(candle.close) for candle in candles]
        volumes = [float(candle.volume) for candle in candles]

        fast_ema = calculate_ema(
            closes, self.config.fast_ema_period
        )
        slow_ema = calculate_ema(
            closes, self.config.slow_ema_period
        )

        previous_fast_ema = calculate_ema(
            closes[:-1], self.config.fast_ema_period
        )
        previous_slow_ema = calculate_ema(
            closes[:-1], self.config.slow_ema_period
        )

        rsi = calculate_rsi(closes, self.config.rsi_period)

        bullish_crossover = (
            previous_fast_ema <= previous_slow_ema
            and fast_ema > slow_ema
        )

        bearish_crossover = (
            previous_fast_ema >= previous_slow_ema
            and fast_ema < slow_ema
        )

        average_volume = (
            sum(volumes[-self.config.volume_period - 1:-1])
            / self.config.volume_period
        )

        current_volume = volumes[-1]

        volume_confirmed = (
            not self.config.require_volume_confirmation
            or current_volume
            >= average_volume * self.config.volume_multiplier
        )

        price = Decimal(str(candles[-1].close))

        stop_loss = price * (
            Decimal("1")
            - Decimal(str(self.config.stop_loss_pct / 100))
        )

        take_profit = price * (
            Decimal("1")
            + Decimal(str(self.config.take_profit_pct / 100))
        )

        metadata = {
            "fast_ema": fast_ema,
            "slow_ema": slow_ema,
            "previous_fast_ema": previous_fast_ema,
            "previous_slow_ema": previous_slow_ema,
            "rsi": rsi,
            "current_volume": current_volume,
            "average_volume": average_volume,
            "volume_confirmed": volume_confirmed,
            "bullish_crossover": bullish_crossover,
            "bearish_crossover": bearish_crossover,
        }

        if (
            bullish_crossover
            and rsi < self.config.rsi_buy_threshold
            and volume_confirmed
        ):
            return StrategySignal(
                strategy_id=self.config.strategy_id,
                symbol=symbol,
                direction=SignalDirection.BUY,
                entry=price,
                stop_loss=stop_loss,
                take_profit=take_profit,
                reason=(
                    "Bullish EMA crossover, RSI confirmation "
                    "and volume confirmation"
                ),
                metadata=metadata,
            )

        if (
            bearish_crossover
            or rsi >= self.config.rsi_sell_threshold
        ):
            return StrategySignal(
                strategy_id=self.config.strategy_id,
                symbol=symbol,
                direction=SignalDirection.SELL,
                entry=price,
                reason="Bearish EMA crossover or RSI exit condition",
                metadata=metadata,
            )

        if bullish_crossover and not volume_confirmed:
            reason = "Bullish crossover rejected: insufficient volume"
        else:
            reason = "No entry or exit condition met"

        return self._hold(symbol, reason, metadata)

    def generate_exit_signal(
        self,
        symbol: str,
        current_price: Decimal,
        entry_price: Decimal,
    ) -> StrategySignal:
        current_price = Decimal(str(current_price))
        entry_price = Decimal(str(entry_price))

        stop_loss = entry_price * (
            Decimal("1")
            - Decimal(str(self.config.stop_loss_pct / 100))
        )

        take_profit = entry_price * (
            Decimal("1")
            + Decimal(str(self.config.take_profit_pct / 100))
        )

        if current_price <= stop_loss:
            reason = "Stop-loss price reached"
        elif current_price >= take_profit:
            reason = "Take-profit price reached"
        else:
            return self._hold(
                symbol,
                "Neither stop-loss nor take-profit reached",
                {
                    "current_price": str(current_price),
                    "stop_loss": str(stop_loss),
                    "take_profit": str(take_profit),
                },
            )

        return StrategySignal(
            strategy_id=self.config.strategy_id,
            symbol=symbol,
            direction=SignalDirection.SELL,
            entry=current_price,
            reason=reason,
            metadata={
                "position_entry": str(entry_price),
                "stop_loss": str(stop_loss),
                "take_profit": str(take_profit),
            },
        )

    def _hold(self, symbol, reason, metadata=None):
        return StrategySignal(
            strategy_id=self.config.strategy_id,
            symbol=symbol,
            direction=SignalDirection.HOLD,
            reason=reason,
            metadata=metadata or {},
        )