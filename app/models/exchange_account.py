
from decimal import Decimal

from sqlalchemy import Boolean, CheckConstraint, Numeric, String, text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import BaseModel


class ExchangeAccount(BaseModel):
    __tablename__ = "exchange_accounts"

    __table_args__ = (
        CheckConstraint(
            "environment IN ('paper', 'live')",
            name="ck_exchange_accounts_environment",
        ),
        CheckConstraint(
            "paper_balance >= 0",
            name="ck_exchange_accounts_paper_balance",
        ),
    )

    exchange_name: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        index=True,
    )

    account_name: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    environment: Mapped[str] = mapped_column(
        String(10),
        default="paper",
        server_default=text("'paper'"),
        nullable=False,
    )

    quote_currency: Mapped[str] = mapped_column(
        String(20),
        default="USDT",
        server_default=text("'USDT'"),
        nullable=False,
    )

    paper_balance: Mapped[Decimal] = mapped_column(
        Numeric(20, 8),
        default=Decimal("10000"),
        server_default=text("10000"),
        nullable=False,
    )

    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        server_default=text("true"),
        nullable=False,
    )
