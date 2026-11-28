
import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Numeric,
    String,
    text,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import BaseModel


class Trade(BaseModel):
    __tablename__ = "trades"

    __table_args__ = (
        CheckConstraint(
            "side IN ('BUY', 'SELL')",
            name="ck_trades_side",
        ),
        CheckConstraint(
            "quantity > 0",
            name="ck_trades_quantity",
        ),
        CheckConstraint(
            "price > 0",
            name="ck_trades_price",
        ),
        CheckConstraint(
            "quote_amount > 0",
            name="ck_trades_quote_amount",
        ),
        CheckConstraint(
            "fee_amount >= 0",
            name="ck_trades_fee_amount",
        ),
    )

    order_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("orders.id"),
        nullable=False,
        index=True,
    )

    exchange_account_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("exchange_accounts.id"),
        nullable=False,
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

    fee_amount: Mapped[Decimal] = mapped_column(
        Numeric(30, 12),
        default=Decimal("0"),
        server_default=text("0"),
        nullable=False,
    )

    fee_currency: Mapped[str] = mapped_column(
        String(20),
        default="USDT",
        server_default=text("'USDT'"),
        nullable=False,
    )

    realized_pnl: Mapped[Decimal] = mapped_column(
        Numeric(30, 12),
        default=Decimal("0"),
        server_default=text("0"),
        nullable=False,
    )

    executed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=text("now()"),
        nullable=False,
    )
