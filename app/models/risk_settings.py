
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    ForeignKey,
    Integer,
    Numeric,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import BaseModel


class RiskSettings(BaseModel):
    __tablename__ = "risk_settings"

    __table_args__ = (
        CheckConstraint(
            "risk_per_trade_pct > 0 AND risk_per_trade_pct <= 100",
            name="ck_risk_settings_risk_per_trade",
        ),
        CheckConstraint(
            "max_coin_exposure_pct > 0 AND max_coin_exposure_pct <= 100",
            name="ck_risk_settings_coin_exposure",
        ),
        CheckConstraint(
            "max_account_exposure_pct > 0 AND max_account_exposure_pct <= 100",
            name="ck_risk_settings_account_exposure",
        ),
        CheckConstraint(
            "max_daily_loss_pct > 0 AND max_daily_loss_pct <= 100",
            name="ck_risk_settings_daily_loss",
        ),
        CheckConstraint(
            "max_drawdown_pct > 0 AND max_drawdown_pct <= 100",
            name="ck_risk_settings_drawdown",
        ),
        CheckConstraint(
            "max_open_positions >= 1",
            name="ck_risk_settings_open_positions",
        ),
    )

    exchange_account_id: Mapped[object] = mapped_column(
        ForeignKey("exchange_accounts.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
        index=True,
    )

    risk_per_trade_pct: Mapped[float] = mapped_column(
        Numeric(8, 4),
        default=1.0,
        server_default=text("1.0"),
        nullable=False,
    )

    max_coin_exposure_pct: Mapped[float] = mapped_column(
        Numeric(8, 4),
        default=10.0,
        server_default=text("10.0"),
        nullable=False,
    )

    max_account_exposure_pct: Mapped[float] = mapped_column(
        Numeric(8, 4),
        default=50.0,
        server_default=text("50.0"),
        nullable=False,
    )

    max_open_positions: Mapped[int] = mapped_column(
        Integer,
        default=5,
        server_default=text("5"),
        nullable=False,
    )

    max_daily_loss_pct: Mapped[float] = mapped_column(
        Numeric(8, 4),
        default=3.0,
        server_default=text("3.0"),
        nullable=False,
    )

    max_drawdown_pct: Mapped[float] = mapped_column(
        Numeric(8, 4),
        default=10.0,
        server_default=text("10.0"),
        nullable=False,
    )

    is_enabled: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        server_default=text("true"),
        nullable=False,
    )
