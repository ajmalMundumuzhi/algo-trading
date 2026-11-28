
import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Numeric,
    String,
    Text,
    text,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import BaseModel


class Order(BaseModel):
    __tablename__ = "orders"

    __table_args__ = (
        CheckConstraint(
            "side IN ('BUY', 'SELL')",
            name="ck_orders_side",
        ),
        CheckConstraint(
            "order_type IN ('market')",
            name="ck_orders_type",
        ),
        CheckConstraint(
            "status IN ('filled', 'cancelled', 'rejected')",
            name="ck_orders_status",
        ),
        CheckConstraint(
            "quantity > 0",
            name="ck_orders_quantity",
        ),
        CheckConstraint(
            "price > 0",
            name="ck_orders_price",
        ),
        CheckConstraint(
            "quote_amount > 0",
            name="ck_orders_quote_amount",
        ),
    )

    exchange_account_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("exchange_accounts.id"),
        nullable=False,
        index=True,
    )

    trade_proposal_id: Mapped[str | None] = mapped_column(
        String(100),
        ForeignKey("trade_proposals.proposal_id", ondelete="RESTRICT"),
        nullable=True,
        unique=True,
        index=True,
    )

    symbol: Mapped[str] = mapped_column(
        String(40),
        nullable=False,
        index=True,
    )

    side: Mapped[str] = mapped_column(
        String(4),
        nullable=False,
    )

    order_type: Mapped[str] = mapped_column(
        String(20),
        default="market",
        server_default=text("'market'"),
        nullable=False,
    )

    status: Mapped[str] = mapped_column(
        String(20),
        default="filled",
        server_default=text("'filled'"),
        nullable=False,
    )

    quantity: Mapped[Decimal] = mapped_column(
        Numeric(30, 12),
        nullable=False,
    )

    price: Mapped[Decimal] = mapped_column(
        Numeric(30, 12),
        nullable=False,
    )

    quote_amount: Mapped[Decimal] = mapped_column(
        Numeric(30, 12),
        nullable=False,
    )

    strategy_id: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
    )

    reason: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    executed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=text("now()"),
        nullable=False,
    )
