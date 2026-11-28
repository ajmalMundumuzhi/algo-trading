
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    Numeric,
    String,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import BaseModel


class Position(BaseModel):
    __tablename__ = "positions"

    __table_args__ = (
        UniqueConstraint(
            "exchange_account_id",
            "symbol",
            name="uq_positions_account_symbol",
        ),
        CheckConstraint("quantity > 0", name="ck_positions_quantity"),
        CheckConstraint(
            "average_entry_price > 0",
            name="ck_positions_average_entry_price",
        ),
        CheckConstraint(
            "remaining_entry_fee >= 0",
            name="ck_positions_remaining_entry_fee",
        ),
    )

    exchange_account_id: Mapped[object] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("exchange_accounts.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    symbol: Mapped[str] = mapped_column(
        String(40),
        nullable=False,
        index=True,
    )

    quantity: Mapped[Decimal] = mapped_column(
        Numeric(30, 12),
        nullable=False,
    )

    average_entry_price: Mapped[Decimal] = mapped_column(
        Numeric(30, 12),
        nullable=False,
    )

    remaining_entry_fee: Mapped[Decimal] = mapped_column(
        Numeric(30, 12),
        nullable=False,
        default=Decimal("0"),
        server_default=text("0"),
    )
