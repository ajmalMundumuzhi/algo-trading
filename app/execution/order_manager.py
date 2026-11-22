
from decimal import Decimal

from app.agents.strategy.schemas import StrategySignal
from app.execution.paper_executor import PaperExecutor


class OrderManager:

    def __init__(self, executor: PaperExecutor):
        self.executor = executor

    def process_signal(
        self,
        signal: StrategySignal,
        quantity: Decimal,
    ) -> dict:
        return self.executor.execute(
            signal=signal,
            quantity=quantity,
        )
