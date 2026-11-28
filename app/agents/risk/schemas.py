
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class RiskLimits(BaseModel):
    model_config = ConfigDict(extra="forbid")

    risk_per_trade_pct: Decimal = Field(gt=0, le=100)
    max_coin_exposure_pct: Decimal = Field(gt=0, le=100)
    max_account_exposure_pct: Decimal = Field(gt=0, le=100)
    max_open_positions: int = Field(ge=1)
    max_daily_loss_pct: Decimal = Field(gt=0, le=100)
    max_drawdown_pct: Decimal = Field(gt=0, le=100)


class OpenPosition(BaseModel):
    model_config = ConfigDict(extra="forbid")

    symbol: str = Field(min_length=1)
    exposure_value: Decimal = Field(ge=0)


class RiskAssessmentRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    symbol: str = Field(min_length=1)
    direction: Literal["BUY", "SELL"]

    account_balance: Decimal = Field(gt=0)
    entry_price: Decimal = Field(gt=0)
    stop_loss: Decimal = Field(gt=0)
    take_profit: Decimal | None = Field(default=None, gt=0)

    daily_loss_pct: Decimal = Field(ge=0)
    drawdown_pct: Decimal = Field(ge=0)

    open_positions: list[OpenPosition] = Field(default_factory=list)
    risk_limits: RiskLimits


class RiskAssessmentResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["approved", "rejected"]
    symbol: str
    direction: Literal["BUY", "SELL"]

    risk_amount: Decimal | None = None
    risk_per_unit: Decimal | None = None
    quantity: Decimal | None = None
    position_value: Decimal | None = None

    total_exposure_after_trade: Decimal | None = None
    coin_exposure_after_trade: Decimal | None = None

    reasons: list[str] = Field(default_factory=list)
