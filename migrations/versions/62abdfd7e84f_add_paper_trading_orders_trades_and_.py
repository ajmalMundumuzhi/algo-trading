
"""add paper trading orders trades and positions

Revision ID: 62abdfd7e84f
Revises: a9912bca6a8d
Create Date: 2026-11-23 19:39:04.376602
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "62abdfd7e84f"
down_revision: Union[str, Sequence[str], None] = "a9912bca6a8d"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "orders",
        sa.Column("exchange_account_id", sa.UUID(), nullable=False),
        sa.Column("symbol", sa.String(length=40), nullable=False),
        sa.Column("side", sa.String(length=4), nullable=False),
        sa.Column(
            "order_type",
            sa.String(length=20),
            server_default=sa.text("'market'"),
            nullable=False,
        ),
        sa.Column(
            "status",
            sa.String(length=20),
            server_default=sa.text("'filled'"),
            nullable=False,
        ),
        sa.Column(
            "quantity",
            sa.Numeric(precision=30, scale=12),
            nullable=False,
        ),
        sa.Column(
            "price",
            sa.Numeric(precision=30, scale=12),
            nullable=False,
        ),
        sa.Column(
            "quote_amount",
            sa.Numeric(precision=30, scale=12),
            nullable=False,
        ),
        sa.Column("strategy_id", sa.String(length=100), nullable=True),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column(
            "executed_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "order_type IN ('market')",
            name="ck_orders_type",
        ),
        sa.CheckConstraint(
            "side IN ('BUY', 'SELL')",
            name="ck_orders_side",
        ),
        sa.CheckConstraint(
            "status IN ('filled', 'cancelled', 'rejected')",
            name="ck_orders_status",
        ),
        sa.CheckConstraint(
            "price > 0",
            name="ck_orders_price",
        ),
        sa.CheckConstraint(
            "quantity > 0",
            name="ck_orders_quantity",
        ),
        sa.CheckConstraint(
            "quote_amount > 0",
            name="ck_orders_quote_amount",
        ),
        sa.ForeignKeyConstraint(
            ["exchange_account_id"],
            ["exchange_accounts.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_index(
        op.f("ix_orders_exchange_account_id"),
        "orders",
        ["exchange_account_id"],
        unique=False,
    )

    op.create_index(
        op.f("ix_orders_symbol"),
        "orders",
        ["symbol"],
        unique=False,
    )

    op.create_table(
        "positions",
        sa.Column("exchange_account_id", sa.UUID(), nullable=False),
        sa.Column("symbol", sa.String(length=40), nullable=False),
        sa.Column(
            "quantity",
            sa.Numeric(precision=30, scale=12),
            nullable=False,
        ),
        sa.Column(
            "average_entry_price",
            sa.Numeric(precision=30, scale=12),
            nullable=False,
        ),
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "average_entry_price > 0",
            name="ck_positions_average_entry_price",
        ),
        sa.CheckConstraint(
            "quantity > 0",
            name="ck_positions_quantity",
        ),
        sa.ForeignKeyConstraint(
            ["exchange_account_id"],
            ["exchange_accounts.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "exchange_account_id",
            "symbol",
            name="uq_positions_account_symbol",
        ),
    )

    op.create_index(
        op.f("ix_positions_exchange_account_id"),
        "positions",
        ["exchange_account_id"],
        unique=False,
    )

    op.create_table(
        "trades",
        sa.Column("order_id", sa.UUID(), nullable=False),
        sa.Column("exchange_account_id", sa.UUID(), nullable=False),
        sa.Column("symbol", sa.String(length=40), nullable=False),
        sa.Column("side", sa.String(length=4), nullable=False),
        sa.Column(
            "quantity",
            sa.Numeric(precision=30, scale=12),
            nullable=False,
        ),
        sa.Column(
            "price",
            sa.Numeric(precision=30, scale=12),
            nullable=False,
        ),
        sa.Column(
            "quote_amount",
            sa.Numeric(precision=30, scale=12),
            nullable=False,
        ),
        sa.Column(
            "fee_amount",
            sa.Numeric(precision=30, scale=12),
            server_default=sa.text("0"),
            nullable=False,
        ),
        sa.Column(
            "fee_currency",
            sa.String(length=20),
            server_default=sa.text("'USDT'"),
            nullable=False,
        ),
        sa.Column(
            "realized_pnl",
            sa.Numeric(precision=30, scale=12),
            server_default=sa.text("0"),
            nullable=False,
        ),
        sa.Column(
            "executed_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "side IN ('BUY', 'SELL')",
            name="ck_trades_side",
        ),
        sa.CheckConstraint(
            "fee_amount >= 0",
            name="ck_trades_fee_amount",
        ),
        sa.CheckConstraint(
            "price > 0",
            name="ck_trades_price",
        ),
        sa.CheckConstraint(
            "quantity > 0",
            name="ck_trades_quantity",
        ),
        sa.CheckConstraint(
            "quote_amount > 0",
            name="ck_trades_quote_amount",
        ),
        sa.ForeignKeyConstraint(
            ["exchange_account_id"],
            ["exchange_accounts.id"],
        ),
        sa.ForeignKeyConstraint(
            ["order_id"],
            ["orders.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_index(
        op.f("ix_trades_exchange_account_id"),
        "trades",
        ["exchange_account_id"],
        unique=False,
    )

    op.create_index(
        op.f("ix_trades_order_id"),
        "trades",
        ["order_id"],
        unique=False,
    )

    op.create_index(
        op.f("ix_trades_symbol"),
        "trades",
        ["symbol"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        op.f("ix_trades_symbol"),
        table_name="trades",
    )
    op.drop_index(
        op.f("ix_trades_order_id"),
        table_name="trades",
    )
    op.drop_index(
        op.f("ix_trades_exchange_account_id"),
        table_name="trades",
    )
    op.drop_table("trades")

    op.drop_index(
        op.f("ix_positions_exchange_account_id"),
        table_name="positions",
    )
    op.drop_table("positions")

    op.drop_index(
        op.f("ix_orders_symbol"),
        table_name="orders",
    )
    op.drop_index(
        op.f("ix_orders_exchange_account_id"),
        table_name="orders",
    )
    op.drop_table("orders")
