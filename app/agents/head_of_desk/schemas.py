
from datetime import datetime, timezone
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class HeadOfDeskInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    symbol: str = Field(min_length=1)
    timeframe: str = Field(min_length=1)

    technical_report: dict[str, Any]
    news_report: dict[str, Any]
    research_report: dict[str, Any]
    strategy_signal: dict[str, Any]


class ReportValidationResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    agent: str
    is_valid: bool
    status: Literal["available", "invalid", "missing", "stale"]
    errors: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class AgentAgreement(BaseModel):
    model_config = ConfigDict(extra="forbid")

    decision: Literal["BUY", "SELL", "HOLD"]
    agreement_score: float = Field(ge=0, le=100)
    supporting_agents: list[str] = Field(default_factory=list)
    conflicting_agents: list[str] = Field(default_factory=list)
    reasons: list[str] = Field(default_factory=list)
    risks: list[str] = Field(default_factory=list)


class TradeProposal(BaseModel):
    model_config = ConfigDict(extra="forbid")

    proposal_id: str
    symbol: str
    timeframe: str

    decision: Literal["BUY", "SELL", "HOLD"]

    entry_price: float | None = Field(default=None, gt=0)
    stop_loss: float | None = Field(default=None, gt=0)
    take_profit: float | None = Field(default=None, gt=0)

    strategy_id: str | None = None

    agreement_score: float = Field(default=0, ge=0, le=100)

    supporting_agents: list[str] = Field(default_factory=list)
    conflicting_agents: list[str] = Field(default_factory=list)

    reasons: list[str] = Field(default_factory=list)
    risks: list[str] = Field(default_factory=list)
    evidence: dict[str, Any] = Field(default_factory=dict)

    risk_validation_status: Literal[
        "pending", "approved", "rejected"
    ] = "pending"

    human_approval_required: bool = True
    approval_status: Literal[
        "pending", "approved", "rejected"
    ] = "pending"

    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )

    @model_validator(mode="after")
    def validate_trade_prices(self):
        if self.decision == "BUY":
            if self.entry_price is None:
                raise ValueError("BUY proposal requires entry_price")
            if self.stop_loss is None:
                raise ValueError("BUY proposal requires stop_loss")
            if self.take_profit is None:
                raise ValueError("BUY proposal requires take_profit")

            if self.stop_loss >= self.entry_price:
                raise ValueError("BUY stop_loss must be below entry_price")

            if self.take_profit <= self.entry_price:
                raise ValueError("BUY take_profit must be above entry_price")

        elif self.decision == "SELL":
            if self.entry_price is None:
                raise ValueError("SELL proposal requires entry_price")
            if self.stop_loss is None:
                raise ValueError("SELL proposal requires stop_loss")
            if self.take_profit is None:
                raise ValueError("SELL proposal requires take_profit")

            if self.stop_loss <= self.entry_price:
                raise ValueError("SELL stop_loss must be above entry_price")

            if self.take_profit >= self.entry_price:
                raise ValueError("SELL take_profit must be below entry_price")

        return self


class HeadOfDeskResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["proposal_ready", "hold", "rejected"]
    symbol: str
    timeframe: str

    proposal: TradeProposal | None = None

    report_validation: list[ReportValidationResult] = Field(
        default_factory=list
    )

    agreement: AgentAgreement | None = None

    reasons: list[str] = Field(default_factory=list)

    generated_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )
