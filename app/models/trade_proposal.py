
import enum
from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    JSON,
    Numeric,
    String,
    text,
)
from sqlalchemy.dialects.postgresql import UUID as PostgreSQLUUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import BaseModel


class ProposalDecision(str, enum.Enum):
    BUY = "BUY"
    SELL = "SELL"
    HOLD = "HOLD"


class ProposalApprovalStatus(str, enum.Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    EXPIRED = "expired"


class ProposalRiskStatus(str, enum.Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"


class ProposalExecutionStatus(str, enum.Enum):
    PENDING = "pending"
    EXECUTED = "executed"


class TradeProposalRecord(BaseModel):
    __tablename__ = "trade_proposals"

    __table_args__ = (
        CheckConstraint(
            "decision IN ('BUY', 'SELL', 'HOLD')",
            name="ck_trade_proposals_decision",
        ),
        CheckConstraint(
            "approval_status IN ('pending', 'approved', 'rejected', 'expired')",
            name="ck_trade_proposals_approval_status",
        ),
        CheckConstraint(
            "risk_validation_status IN ('pending', 'approved', 'rejected')",
            name="ck_trade_proposals_risk_status",
        ),
        CheckConstraint(
            "execution_status IN ('pending', 'executed')",
            name="ck_trade_proposals_execution_status",
        ),
        CheckConstraint(
            "agreement_score >= 0 AND agreement_score <= 100",
            name="ck_trade_proposals_agreement_score",
        ),
        CheckConstraint(
            "entry_price IS NULL OR entry_price > 0",
            name="ck_trade_proposals_entry_price",
        ),
        CheckConstraint(
            "stop_loss IS NULL OR stop_loss > 0",
            name="ck_trade_proposals_stop_loss",
        ),
        CheckConstraint(
            "take_profit IS NULL OR take_profit > 0",
            name="ck_trade_proposals_take_profit",
        ),
        Index("ix_trade_proposals_symbol", "symbol"),
        Index("ix_trade_proposals_approval_status", "approval_status"),
        Index("ix_trade_proposals_exchange_account_id", "exchange_account_id"),
        Index("ix_trade_proposals_expires_at", "expires_at"),
    )

    proposal_id: Mapped[str] = mapped_column(
        String(100),
        unique=True,
        nullable=False,
        index=True,
    )

    exchange_account_id: Mapped[UUID | None] = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        ForeignKey("exchange_accounts.id", ondelete="RESTRICT"),
        nullable=True,
    )

    symbol: Mapped[str] = mapped_column(String(40), nullable=False)
    timeframe: Mapped[str] = mapped_column(String(20), nullable=False)
    decision: Mapped[str] = mapped_column(String(10), nullable=False)

    entry_price: Mapped[float | None] = mapped_column(
        Numeric(30, 12), nullable=True
    )
    stop_loss: Mapped[float | None] = mapped_column(
        Numeric(30, 12), nullable=True
    )
    take_profit: Mapped[float | None] = mapped_column(
        Numeric(30, 12), nullable=True
    )

    strategy_id: Mapped[str | None] = mapped_column(
        String(100), nullable=True
    )

    agreement_score: Mapped[float] = mapped_column(
        Numeric(8, 6), nullable=False
    )

    supporting_agents: Mapped[list] = mapped_column(
        JSON, nullable=False, default=list
    )
    conflicting_agents: Mapped[list] = mapped_column(
        JSON, nullable=False, default=list
    )
    reasons: Mapped[list] = mapped_column(
        JSON, nullable=False, default=list
    )
    risks: Mapped[list] = mapped_column(
        JSON, nullable=False, default=list
    )
    evidence: Mapped[dict] = mapped_column(
        JSON, nullable=False, default=dict
    )

    human_approval_required: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default=text("true"),
    )

    approval_status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="pending",
        server_default=text("'pending'"),
    )

    risk_validation_status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="pending",
        server_default=text("'pending'"),
    )

    risk_assessment: Mapped[dict | None] = mapped_column(
        JSON, nullable=True
    )

    risk_assessed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    approved_by: Mapped[UUID | None] = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=True,
    )

    approved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    rejected_by: Mapped[UUID | None] = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=True,
    )

    rejected_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    approval_note: Mapped[str | None] = mapped_column(
        String(1000), nullable=True
    )

    execution_status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="pending",
        server_default=text("'pending'"),
    )

    executed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    proposal_created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )

    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
