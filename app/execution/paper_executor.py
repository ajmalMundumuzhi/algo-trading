
from decimal import Decimal

from app.agents.strategy.schemas import SignalDirection, StrategySignal


class PaperExecutor:

    def __init__(self, initial_balance: Decimal = Decimal("10000")):
        if initial_balance <= 0:
            raise ValueError("Initial balance must be positive")

        self.balance = initial_balance
        self.positions: dict[str, Decimal] = {}
        self.trades: list[dict] = []

    def execute(
        self,
        signal: StrategySignal,
        quantity: Decimal,
    ) -> dict:
        if quantity <= 0:
            raise ValueError("Quantity must be positive")

        if signal.direction == SignalDirection.HOLD:
            return {
                "status": "ignored",
                "reason": "HOLD signal does not execute an order",
            }

        if signal.entry is None or signal.entry <= 0:
            raise ValueError("A valid execution price is required")

        symbol = signal.symbol
        price = signal.entry
        value = price * quantity

        if signal.direction == SignalDirection.BUY:
            if value > self.balance:
                raise ValueError("Insufficient paper balance")

            self.balance -= value
            self.positions[symbol] = (
                self.positions.get(symbol, Decimal("0")) + quantity
            )

        elif signal.direction == SignalDirection.SELL:
            current_quantity = self.positions.get(
                symbol, Decimal("0")
            )

            if quantity > current_quantity:
                raise ValueError("Insufficient paper position")

            self.positions[symbol] = current_quantity - quantity
            self.balance += value

        trade = {
            "symbol": symbol,
            "direction": signal.direction.value,
            "quantity": quantity,
            "price": price,
            "value": value,
            "strategy_id": signal.strategy_id,
            "reason": signal.reason,
        }

        self.trades.append(trade)

        return {
            "status": "executed",
            "trade": trade,
            "remaining_balance": self.balance,
            "remaining_position": self.positions.get(
                symbol, Decimal("0")
            ),
        }
