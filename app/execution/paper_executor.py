
from decimal import Decimal
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.agents.strategy.schemas import SignalDirection, StrategySignal
from app.models.exchange_account import ExchangeAccount
from app.models.order import Order
from app.models.position import Position
from app.models.trade import Trade


class PaperExecutor:
    def __init__(
        self,
        session: Session,
        exchange_account_id: UUID,
        fee_rate: Decimal = Decimal("0.001"),
    ):
        if fee_rate < 0:
            raise ValueError("Fee rate cannot be negative")

        self.session = session
        self.exchange_account_id = exchange_account_id
        self.fee_rate = fee_rate

    def execute(
        self,
        signal: StrategySignal,
        quantity: Decimal,
        trade_proposal_id: str | None = None,
    ) -> dict:
        quantity = Decimal(str(quantity))

        if quantity <= 0:
            raise ValueError("Quantity must be positive")

        direction = signal.direction.value

        if direction == SignalDirection.HOLD.value:
            return {"status": "ignored", "reason": "Hold signal"}

        if direction not in {
            SignalDirection.BUY.value,
            SignalDirection.SELL.value,
        }:
            raise ValueError("Unsupported signal direction")

        if signal.entry is None:
            raise ValueError("Signal entry price is required")

        price = Decimal(str(signal.entry))

        if price <= 0:
            raise ValueError("Entry price must be positive")

        symbol = signal.symbol
        quote_amount = price * quantity
        fee_amount = quote_amount * self.fee_rate

        try:
            if trade_proposal_id is not None:
                existing_order = self.session.execute(
                    select(Order).where(
                        Order.trade_proposal_id == trade_proposal_id
                    )
                ).scalar_one_or_none()

                if existing_order is not None:
                    raise ValueError(
                        "This proposal has already created an order"
                    )

            account = self.session.execute(
                select(ExchangeAccount)
                .where(
                    ExchangeAccount.id == self.exchange_account_id,
                    ExchangeAccount.is_active.is_(True),
                )
                .with_for_update()
            ).scalar_one_or_none()

            if account is None:
                raise ValueError("Active exchange account not found")

            if account.environment != "paper":
                raise ValueError("Paper execution requires a paper account")

            position = self.session.execute(
                select(Position)
                .where(
                    Position.exchange_account_id == self.exchange_account_id,
                    Position.symbol == symbol,
                )
                .with_for_update()
            ).scalar_one_or_none()

            balance = Decimal(str(account.paper_balance))

            if direction == SignalDirection.BUY.value:
                result = self._execute_buy(
                    account=account,
                    position=position,
                    signal=signal,
                    quantity=quantity,
                    price=price,
                    quote_amount=quote_amount,
                    fee_amount=fee_amount,
                    balance=balance,
                    trade_proposal_id=trade_proposal_id,
                )
            else:
                result = self._execute_sell(
                    account=account,
                    position=position,
                    signal=signal,
                    quantity=quantity,
                    price=price,
                    quote_amount=quote_amount,
                    fee_amount=fee_amount,
                    balance=balance,
                    trade_proposal_id=trade_proposal_id,
                )

            self.session.commit()
            return result

        except IntegrityError as exc:
            self.session.rollback()
            raise ValueError(
                "This proposal has already created an order"
            ) from exc

        except Exception:
            self.session.rollback()
            raise

    def _execute_buy(
        self,
        account,
        position,
        signal,
        quantity,
        price,
        quote_amount,
        fee_amount,
        balance,
        trade_proposal_id,
    ):
        total_cost = quote_amount + fee_amount

        if total_cost > balance:
            raise ValueError("Insufficient paper account balance")

        account.paper_balance = balance - total_cost

        if position is None:
            position = Position(
                exchange_account_id=self.exchange_account_id,
                symbol=signal.symbol,
                quantity=quantity,
                average_entry_price=price,
                remaining_entry_fee=fee_amount,
            )
            self.session.add(position)
        else:
            old_quantity = Decimal(str(position.quantity))
            old_average = Decimal(str(position.average_entry_price))
            old_fee = Decimal(str(position.remaining_entry_fee))

            new_quantity = old_quantity + quantity

            position.average_entry_price = (
                (old_quantity * old_average) + quote_amount
            ) / new_quantity

            position.quantity = new_quantity
            position.remaining_entry_fee = old_fee + fee_amount

        order = self._create_order(
            signal=signal,
            side="BUY",
            quantity=quantity,
            price=price,
            quote_amount=quote_amount,
            trade_proposal_id=trade_proposal_id,
        )

        self.session.add(order)
        self.session.flush()

        trade = Trade(
            order_id=order.id,
            exchange_account_id=self.exchange_account_id,
            symbol=signal.symbol,
            side="BUY",
            quantity=quantity,
            price=price,
            quote_amount=quote_amount,
            fee_amount=fee_amount,
            fee_currency=account.quote_currency,
            realized_pnl=Decimal("0"),
        )

        self.session.add(trade)
        self.session.flush()

        return {
            "status": "executed",
            "side": "BUY",
            "order_id": str(order.id),
            "trade_id": str(trade.id),
            "proposal_id": trade_proposal_id,
            "symbol": signal.symbol,
            "quantity": quantity,
            "price": price,
            "fee": fee_amount,
            "remaining_balance": account.paper_balance,
            "remaining_position": position.quantity,
        }

    def _execute_sell(
        self,
        account,
        position,
        signal,
        quantity,
        price,
        quote_amount,
        fee_amount,
        balance,
        trade_proposal_id,
    ):
        if position is None:
            raise ValueError("No open position available to sell")

        old_quantity = Decimal(str(position.quantity))

        if quantity > old_quantity:
            raise ValueError("Sell quantity exceeds available position")

        average_price = Decimal(str(position.average_entry_price))
        remaining_fee = Decimal(str(position.remaining_entry_fee))

        allocated_entry_fee = remaining_fee * quantity / old_quantity
        realized_pnl = (
            (price - average_price) * quantity
            - allocated_entry_fee
            - fee_amount
        )

        account.paper_balance = balance + quote_amount - fee_amount

        new_quantity = old_quantity - quantity
        new_remaining_fee = remaining_fee - allocated_entry_fee

        if new_quantity == 0:
            self.session.delete(position)
        else:
            position.quantity = new_quantity
            position.remaining_entry_fee = new_remaining_fee

        order = self._create_order(
            signal=signal,
            side="SELL",
            quantity=quantity,
            price=price,
            quote_amount=quote_amount,
            trade_proposal_id=trade_proposal_id,
        )

        self.session.add(order)
        self.session.flush()

        trade = Trade(
            order_id=order.id,
            exchange_account_id=self.exchange_account_id,
            symbol=signal.symbol,
            side="SELL",
            quantity=quantity,
            price=price,
            quote_amount=quote_amount,
            fee_amount=fee_amount,
            fee_currency=account.quote_currency,
            realized_pnl=realized_pnl,
        )

        self.session.add(trade)
        self.session.flush()

        return {
            "status": "executed",
            "side": "SELL",
            "order_id": str(order.id),
            "trade_id": str(trade.id),
            "proposal_id": trade_proposal_id,
            "symbol": signal.symbol,
            "quantity": quantity,
            "price": price,
            "fee": fee_amount,
            "realized_pnl": realized_pnl,
            "remaining_balance": account.paper_balance,
            "remaining_position": new_quantity,
        }

    def _create_order(
        self,
        signal,
        side,
        quantity,
        price,
        quote_amount,
        trade_proposal_id,
    ):
        return Order(
            exchange_account_id=self.exchange_account_id,
            trade_proposal_id=trade_proposal_id,
            symbol=signal.symbol,
            side=side,
            order_type="market",
            status="filled",
            quantity=quantity,
            price=price,
            quote_amount=quote_amount,
            strategy_id=signal.strategy_id,
            reason=signal.reason,
        )
