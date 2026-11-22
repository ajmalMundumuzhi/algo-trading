
from abc import ABC, abstractmethod

from app.agents.strategy.schemas import Candle, StrategyConfig, StrategySignal


class BaseStrategy(ABC):

    def __init__(self, config: StrategyConfig):
        self.config = config

    @abstractmethod
    def generate_signal(
        self,
        symbol: str,
        candles: list[Candle],
    ) -> StrategySignal:
        raise NotImplementedError
