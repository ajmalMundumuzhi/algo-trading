
from decimal import Decimal

import pytest

from app.agents.risk.risk_engine import RiskEngine
from app.agents.risk.schemas import (
    OpenPosition,
    RiskAssessmentRequest,
    RiskLimits,
)


@pytest.fixture
def risk_engine():
    return RiskEngine()


@pytest.fixture
def base_request():
    return RiskAssessmentRequest(
        symbol="BTC/USDT",
        direction="BUY",
        account_balance=Decimal("10000"),
        entry_price=Decimal("100"),
        stop_loss=Decimal("98"),
        take_profit=Decimal("105"),
        daily_loss_pct=Decimal("0"),
        drawdown_pct=Decimal("0"),
        open_positions=[],
        risk_limits=RiskLimits(
            risk_per_trade_pct=Decimal("1"),
            max_coin_exposure_pct=Decimal("60"),
            max_account_exposure_pct=Decimal("80"),
            max_open_positions=5,
            max_daily_loss_pct=Decimal("3"),
            max_drawdown_pct=Decimal("10"),
        ),
    )


def test_approves_valid_buy_trade(risk_engine, base_request):
    result = risk_engine.evaluate(base_request)

    assert result.status == "approved"
    assert result.quantity == Decimal("50")
    assert result.position_value == Decimal("5000")
    assert result.risk_amount == Decimal("100")


def test_approves_valid_sell_trade(risk_engine, base_request):
    request = base_request.model_copy(
        update={
            "direction": "SELL",
            "stop_loss": Decimal("102"),
            "take_profit": Decimal("95"),
        }
    )

    result = risk_engine.evaluate(request)

    assert result.status == "approved"


def test_rejects_buy_with_invalid_stop_loss(risk_engine, base_request):
    request = base_request.model_copy(
        update={"stop_loss": Decimal("101")}
    )

    result = risk_engine.evaluate(request)

    assert result.status == "rejected"
    assert any("BUY stop-loss" in reason for reason in result.reasons)


def test_rejects_sell_with_invalid_stop_loss(risk_engine, base_request):
    request = base_request.model_copy(
        update={
            "direction": "SELL",
            "stop_loss": Decimal("99"),
        }
    )

    result = risk_engine.evaluate(request)

    assert result.status == "rejected"
    assert any("SELL stop-loss" in reason for reason in result.reasons)


def test_rejects_buy_with_invalid_take_profit(risk_engine, base_request):
    request = base_request.model_copy(
        update={"take_profit": Decimal("99")}
    )

    result = risk_engine.evaluate(request)

    assert result.status == "rejected"
    assert any("BUY take-profit" in reason for reason in result.reasons)


def test_rejects_sell_with_invalid_take_profit(risk_engine, base_request):
    request = base_request.model_copy(
        update={
            "direction": "SELL",
            "stop_loss": Decimal("102"),
            "take_profit": Decimal("101"),
        }
    )

    result = risk_engine.evaluate(request)

    assert result.status == "rejected"
    assert any("SELL take-profit" in reason for reason in result.reasons)


def test_rejects_daily_loss_limit(risk_engine, base_request):
    request = base_request.model_copy(
        update={"daily_loss_pct": Decimal("3")}
    )

    result = risk_engine.evaluate(request)

    assert result.status == "rejected"
    assert any("daily loss" in reason.lower() for reason in result.reasons)


def test_rejects_drawdown_limit(risk_engine, base_request):
    request = base_request.model_copy(
        update={"drawdown_pct": Decimal("10")}
    )

    result = risk_engine.evaluate(request)

    assert result.status == "rejected"
    assert any("drawdown" in reason.lower() for reason in result.reasons)


def test_rejects_maximum_open_positions(risk_engine, base_request):
    positions = [
        OpenPosition(
            symbol=f"COIN{i}/USDT",
            exposure_value=Decimal("100"),
        )
        for i in range(5)
    ]

    request = base_request.model_copy(
        update={"open_positions": positions}
    )

    result = risk_engine.evaluate(request)

    assert result.status == "rejected"
    assert any("open positions" in reason.lower() for reason in result.reasons)


def test_rejects_maximum_account_exposure(risk_engine, base_request):
    request = base_request.model_copy(
        update={
            "open_positions": [
                OpenPosition(
                    symbol="ETH/USDT",
                    exposure_value=Decimal("4000"),
                )
            ]
        }
    )

    result = risk_engine.evaluate(request)

    assert result.status == "rejected"
    assert any("account exposure" in reason.lower() for reason in result.reasons)


def test_rejects_maximum_coin_exposure(risk_engine, base_request):
    request = base_request.model_copy(
        update={
            "open_positions": [
                OpenPosition(
                    symbol="BTC/USDT",
                    exposure_value=Decimal("2000"),
                )
            ]
        }
    )

    result = risk_engine.evaluate(request)

    assert result.status == "rejected"
    assert any("per-coin exposure" in reason.lower() for reason in result.reasons)


def test_coin_exposure_is_case_insensitive(risk_engine, base_request):
    request = base_request.model_copy(
        update={
            "open_positions": [
                OpenPosition(
                    symbol="btc/usdt",
                    exposure_value=Decimal("2000"),
                )
            ]
        }
    )

    result = risk_engine.evaluate(request)

    assert result.status == "rejected"
    assert any("per-coin exposure" in reason.lower() for reason in result.reasons)


def test_ignores_exposure_from_other_coins(risk_engine, base_request):
    request = base_request.model_copy(
        update={
            "open_positions": [
                OpenPosition(
                    symbol="ETH/USDT",
                    exposure_value=Decimal("2000"),
                )
            ]
        }
    )

    result = risk_engine.evaluate(request)

    assert result.status == "approved"
    assert result.coin_exposure_after_trade == Decimal("5000")
    assert result.total_exposure_after_trade == Decimal("7000")


def test_rejects_when_multiple_limits_are_exceeded(risk_engine, base_request):
    request = base_request.model_copy(
        update={
            "daily_loss_pct": Decimal("3"),
            "drawdown_pct": Decimal("10"),
        }
    )

    result = risk_engine.evaluate(request)

    assert result.status == "rejected"
    assert len(result.reasons) == 2
