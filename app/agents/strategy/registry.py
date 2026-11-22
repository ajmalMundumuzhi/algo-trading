
from app.agents.strategy.interface import BaseStrategy


class StrategyRegistry:

    def __init__(self):
        self._strategies: dict[str, BaseStrategy] = {}

    def register(self, strategy: BaseStrategy) -> None:
        strategy_id = strategy.config.strategy_id

        if strategy_id in self._strategies:
            raise ValueError(f"Strategy already registered: {strategy_id}")

        self._strategies[strategy_id] = strategy

    def get(self, strategy_id: str) -> BaseStrategy:
        strategy = self._strategies.get(strategy_id)

        if strategy is None:
            raise KeyError(f"Strategy not found: {strategy_id}")

        return strategy

    def list_strategies(self) -> list[str]:
        return list(self._strategies.keys())
