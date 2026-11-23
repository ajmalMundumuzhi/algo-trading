
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation


@dataclass(frozen=True)
class PositionSizeResult:
    risk_amount: Decimal
    risk_per_unit: Decimal
    quantity: Decimal
    position_value: Decimal


def to_decimal(value: Decimal | int | float | str, field_name: str) -> Decimal:
    try:
        result = Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError):
        raise ValueError(f"{field_name} must be a valid number")

    if not result.is_finite():
        raise ValueError(f"{field_name} must be finite")

    return result


def calculate_position_size(
    account_balance: Decimal | int | float | str,
    risk_percentage: Decimal | int | float | str,
    entry_price: Decimal | int | float | str,
    stop_loss: Decimal | int | float | str,
) -> PositionSizeResult:
    balance = to_decimal(account_balance, "account_balance")
    risk_pct = to_decimal(risk_percentage, "risk_percentage")
    entry = to_decimal(entry_price, "entry_price")
    stop = to_decimal(stop_loss, "stop_loss")

    if balance <= 0:
        raise ValueError("Account balance must be greater than zero")

    if not Decimal("0") < risk_pct <= Decimal("100"):
        raise ValueError("Risk percentage must be greater than 0 and at most 100")

    if entry <= 0:
        raise ValueError("Entry price must be greater than zero")

    if stop <= 0:
        raise ValueError("Stop-loss must be greater than zero")

    risk_amount = balance * risk_pct / Decimal("100")
    risk_per_unit = abs(entry - stop)

    if risk_per_unit == 0:
        raise ValueError("Entry price and stop-loss cannot be equal")

    quantity = risk_amount / risk_per_unit
    position_value = quantity * entry

    return PositionSizeResult(
        risk_amount=risk_amount,
        risk_per_unit=risk_per_unit,
        quantity=quantity,
        position_value=position_value,
    )
