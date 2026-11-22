
from app.agents.strategy.registry import StrategyRegistry
from app.agents.strategy.schemas import Candle, StrategySignal


class StrategyEngine:

    def __init__(self, registry: StrategyRegistry):
        self.registry = registry

    def evaluate(
        self,
        strategy_id: str,
        symbol: str,
        candles: list[dict | Candle],
    ) -> StrategySignal:
        strategy = self.registry.get(strategy_id)

        validated_candles = [
            candle if isinstance(candle, Candle) else Candle.model_validate(candle)
            for candle in candles
        ]

        return strategy.generate_signal(
            symbol=symbol,
            candles=validated_candles,
        )
