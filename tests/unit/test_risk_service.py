
from decimal import Decimal

import pytest
from sqlalchemy.orm import Session

from app.agents.risk.risk_service import RiskService
from app.core.database import engine
from app.models.exchange_account import ExchangeAccount
from app.models.position import Position
from app.models.risk_settings import RiskSettings


@pytest.fixture
def db_session():
    connection = engine.connect()
    transaction = connection.begin()

    session = Session(
        bind=connection,
        join_transaction_mode="create_savepoint",
        expire_on_commit=False,
    )

    try:
        yield session
    finally:
        session.close()
        transaction.rollback()
        connection.close()


@pytest.fixture
def paper_account(db_session):
    account = ExchangeAccount(
        exchange_name="binance",
        account_name="Risk Service Test",
        environment="paper",
        quote_currency="USDT",
        paper_balance=Decimal("10000"),
        is_active=True,
    )

    db_session.add(account)
    db_session.flush()

    settings = RiskSettings(
        exchange_account_id=account.id,
        risk_per_trade_pct=Decimal("1"),
        max_coin_exposure_pct=Decimal("10"),
        max_account_exposure_pct=Decimal("50"),
        max_open_positions=5,
        max_daily_loss_pct=Decimal("3"),
        max_drawdown_pct=Decimal("10"),
        is_enabled=True,
    )

    db_session.add(settings)
    db_session.commit()

    return account



def test_valid_trade_receives_risk_approval(
    db_session,
    paper_account,
):
    service = RiskService(session=db_session)

    result = service.assess_trade(
        exchange_account_id=paper_account.id,
        symbol="ETH/USDT",
        direction="BUY",
        entry_price=Decimal("100"),
        stop_loss=Decimal("89"),
        take_profit=Decimal("122"),
    )

    assert result.assessment.status == "approved"
    assert result.assessment.quantity > 0
    assert result.assessment.position_value > 0
    assert result.assessment.position_value <= Decimal("1000")
    assert result.snapshot.request.symbol == "ETH/USDT"



def test_excessive_coin_exposure_is_rejected(
    db_session,
    paper_account,
):
    paper_account.paper_balance = Decimal("8999")

    settings = db_session.query(RiskSettings).filter_by(
        exchange_account_id=paper_account.id
    ).one()

    settings.max_account_exposure_pct = Decimal("100")

    position = Position(
        exchange_account_id=paper_account.id,
        symbol="BTC/USDT",
        quantity=Decimal("0.02"),
        average_entry_price=Decimal("50000"),
        remaining_entry_fee=Decimal("1"),
    )

    db_session.add(position)
    db_session.commit()

    service = RiskService(session=db_session)

    result = service.assess_trade(
        exchange_account_id=paper_account.id,
        symbol="BTC/USDT",
        direction="BUY",
        entry_price=Decimal("100"),
        stop_loss=Decimal("98"),
    )

    assert result.assessment.status == "rejected"
    assert result.assessment.reasons


def test_invalid_stop_loss_is_rejected(
    db_session,
    paper_account,
):
    service = RiskService(session=db_session)

    result = service.assess_trade(
        exchange_account_id=paper_account.id,
        symbol="ETH/USDT",
        direction="BUY",
        entry_price=Decimal("100"),
        stop_loss=Decimal("101"),
    )

    assert result.assessment.status == "rejected"
    assert result.assessment.reasons
