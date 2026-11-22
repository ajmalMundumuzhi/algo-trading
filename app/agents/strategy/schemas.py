from datetime import datetime, timezone
from decimal import Decimal
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field, model_validator


class SignalDirection(str, Enum):
    BUY = "BUY"
    SELL = "SELL"
    HOLD = "HOLD"


class Candle(BaseModel):
    model_config = ConfigDict(extra="ignore")

    timestamp: datetime
    open: Decimal = Field(gt=0)
    high: Decimal = Field(gt=0)
    low: Decimal = Field(gt=0)
    close: Decimal = Field(gt=0)
    volume: Decimal = Field(ge=0)

    @model_validator(mode="after")
    def validate_ohlc(self):
        if self.high < max(self.open, self.close, self.low):
            raise ValueError("Candle high is inconsistent")
        if self.low > min(self.open, self.close, self.high):
            raise ValueError("Candle low is inconsistent")
        return self


class StrategyConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    strategy_id: str = Field(min_length=1)
    enabled: bool = True
    fast_ema_period: int = Field(default=20, ge=2)
    slow_ema_period: int = Field(default=50, ge=3)
    rsi_period: int = Field(default=14, ge=2)
    rsi_buy_threshold: float = Field(default=65, gt=0, lt=100)
    rsi_sell_threshold: float = Field(default=70, gt=0, lt=100)
    stop_loss_pct: float = Field(default=2.0, gt=0, le=20)
    take_profit_pct: float = Field(default=4.0, gt=0, le=50)
    require_volume_confirmation: bool = True
    volume_period: int = Field(default=20, ge=2)
    volume_multiplier: float = Field(default=1.2, gt=0, le=10)

    @model_validator(mode="after")
    def validate_parameters(self):
        if self.fast_ema_period >= self.slow_ema_period:
            raise ValueError("Fast EMA must be shorter than slow EMA")

        if self.rsi_buy_threshold >= self.rsi_sell_threshold:
            raise ValueError("RSI buy threshold must be below sell threshold")

        return self


class StrategySignal(BaseModel):
    model_config = ConfigDict(extra="forbid")

    strategy_id: str
    symbol: str
    direction: SignalDirection
    entry: Decimal | None = None
    stop_loss: Decimal | None = None
    take_profit: Decimal | None = None
    timestamp: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )
    reason: str
    metadata: dict = Field(default_factory=dict)

    @model_validator(mode="after")
    def validate_prices(self):
        if self.direction == SignalDirection.BUY:
            if (
                self.entry is None
                or self.stop_loss is None
                or self.take_profit is None
            ):
                raise ValueError(
                    "BUY signal requires entry, stop loss and take profit"
                )

            if not self.stop_loss < self.entry < self.take_profit:
                raise ValueError("BUY signal prices are inconsistent")

        if self.direction == SignalDirection.SELL:
            if self.entry is None:
                raise ValueError("SELL signal requires an entry price")

        return self