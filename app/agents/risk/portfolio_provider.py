
from dataclasses import dataclass
from datetime import datetime, time, timezone
from decimal import Decimal
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.risk.schemas import (
    OpenPosition,
    RiskAssessmentRequest,
    RiskLimits,
)
from app.models.exchange_account import ExchangeAccount
from app.models.position import Position
from app.models.risk_settings import RiskSettings
from app.models.trade import Trade


ZERO = Decimal("0")
HUNDRED = Decimal("100")


@dataclass(frozen=True)
class PortfolioRiskSnapshot:
    request: RiskAssessmentRequest
    initial_capital: Decimal
    estimated_equity: Decimal
    daily_realized_pnl: Decimal
    cumulative_realized_pnl: Decimal
    realized_drawdown_pct: Decimal
    drawdown_method: str


def build_portfolio_risk_snapshot(
    session: Session,
    exchange_account_id: UUID,
    symbol: str,
    direction: str,
    entry_price: Decimal,
    stop_loss: Decimal,
    take_profit: Decimal | None = None,
    now: datetime | None = None,
) -> PortfolioRiskSnapshot:
    if not symbol or not symbol.strip():
        raise ValueError("Symbol cannot be empty")

    symbol = symbol.strip().upper()
    direction = direction.upper()

    if direction not in {"BUY", "SELL"}:
        raise ValueError("Direction must be BUY or SELL")

    if now is None:
        now = datetime.now(timezone.utc)
    elif now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)
    else:
        now = now.astimezone(timezone.utc)

    account = session.get(ExchangeAccount, exchange_account_id)

    if account is None:
        raise ValueError("Exchange account was not found")

    if not account.is_active:
        raise ValueError("Exchange account is inactive")

    if account.environment != "paper":
        raise ValueError("Risk provider only supports paper accounts")

    settings = session.scalar(
        select(RiskSettings).where(
            RiskSettings.exchange_account_id == exchange_account_id
        )
    )

    if settings is None:
        raise ValueError("Risk settings are not configured for this account")

    if not settings.is_enabled:
        raise ValueError("Risk management is disabled for this account")

    positions = list(
        session.scalars(
            select(Position).where(
                Position.exchange_account_id == exchange_account_id
            )
        ).all()
    )

    trades = list(
        session.scalars(
            select(Trade)
            .where(
                Trade.exchange_account_id == exchange_account_id
            )
            .order_by(Trade.executed_at.asc(), Trade.id.asc())
        ).all()
    )

    open_positions = [
        OpenPosition(
            symbol=position.symbol.upper(),
            exposure_value=(
                Decimal(position.quantity)
                * Decimal(position.average_entry_price)
            ),
        )
        for position in positions
    ]

    open_position_cost = sum(
        (position.exposure_value for position in open_positions),
        ZERO,
    )

    remaining_entry_fees = sum(
        (Decimal(position.remaining_entry_fee) for position in positions),
        ZERO,
    )

    cumulative_realized_pnl = sum(
        (Decimal(trade.realized_pnl) for trade in trades),
        ZERO,
    )

    initial_capital = (
        Decimal(account.paper_balance)
        + open_position_cost
        + remaining_entry_fees
        - cumulative_realized_pnl
    )

    if initial_capital <= ZERO:
        raise ValueError("Unable to determine a valid initial account capital")

    estimated_equity = (
        Decimal(account.paper_balance) + open_position_cost
    )

    today_start = datetime.combine(
        now.date(),
        time.min,
        tzinfo=timezone.utc,
    )

    daily_realized_pnl = sum(
        (
            Decimal(trade.realized_pnl)
            for trade in trades
            if trade.executed_at >= today_start
        ),
        ZERO,
    )

    daily_loss_pct = (
        max(ZERO, -daily_realized_pnl)
        / initial_capital
        * HUNDRED
    )

    running_equity = initial_capital
    peak_equity = initial_capital
    maximum_drawdown = ZERO

    for trade in trades:
        running_equity += Decimal(trade.realized_pnl)
        peak_equity = max(peak_equity, running_equity)

        if peak_equity > ZERO:
            current_drawdown = (
                (peak_equity - running_equity)
                / peak_equity
                * HUNDRED
            )
            maximum_drawdown = max(
                maximum_drawdown,
                current_drawdown,
            )

    risk_limits = RiskLimits(
        risk_per_trade_pct=Decimal(settings.risk_per_trade_pct),
        max_coin_exposure_pct=Decimal(settings.max_coin_exposure_pct),
        max_account_exposure_pct=Decimal(
            settings.max_account_exposure_pct
        ),
        max_open_positions=settings.max_open_positions,
        max_daily_loss_pct=Decimal(settings.max_daily_loss_pct),
        max_drawdown_pct=Decimal(settings.max_drawdown_pct),
    )

    request = RiskAssessmentRequest(
        symbol=symbol,
        direction=direction,
        account_balance=estimated_equity,
        entry_price=Decimal(entry_price),
        stop_loss=Decimal(stop_loss),
        take_profit=(
            Decimal(take_profit)
            if take_profit is not None
            else None
        ),
        daily_loss_pct=daily_loss_pct,
        drawdown_pct=maximum_drawdown,
        open_positions=open_positions,
        risk_limits=risk_limits,
    )

    return PortfolioRiskSnapshot(
        request=request,
        initial_capital=initial_capital,
        estimated_equity=estimated_equity,
        daily_realized_pnl=daily_realized_pnl,
        cumulative_realized_pnl=cumulative_realized_pnl,
        realized_drawdown_pct=maximum_drawdown,
        drawdown_method="realized_pnl_only",
    )
