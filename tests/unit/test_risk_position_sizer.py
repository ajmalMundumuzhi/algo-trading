
from decimal import Decimal

import pytest

from app.agents.risk.position_sizer import calculate_position_size


def test_calculates_position_size():
    result = calculate_position_size(
        account_balance="10000",
        risk_percentage="1",
        entry_price="100",
        stop_loss="98",
    )

    assert result.risk_amount == Decimal("100")
    assert result.risk_per_unit == Decimal("2")
    assert result.quantity == Decimal("50")
    assert result.position_value == Decimal("5000")


def test_supports_sell_position_sizing():
    result = calculate_position_size(
        account_balance="10000",
        risk_percentage="1",
        entry_price="100",
        stop_loss="102",
    )

    assert result.quantity == Decimal("50")


@pytest.mark.parametrize(
    "balance,risk,entry,stop",
    [
        ("0", "1", "100", "98"),
        ("10000", "0", "100", "98"),
        ("10000", "101", "100", "98"),
        ("10000", "1", "0", "98"),
        ("10000", "1", "100", "0"),
        ("10000", "1", "100", "100"),
    ],
)
def test_rejects_invalid_inputs(balance, risk, entry, stop):
    with pytest.raises(ValueError):
        calculate_position_size(balance, risk, entry, stop)


def test_rejects_non_finite_values():
    with pytest.raises(ValueError):
        calculate_position_size(
            account_balance="NaN",
            risk_percentage="1",
            entry_price="100",
            stop_loss="98",
        )
