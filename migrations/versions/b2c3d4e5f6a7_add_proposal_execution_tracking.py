
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "b2c3d4e5f6a7"
down_revision = "f1a2b3c4d5e6"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "trade_proposals",
        sa.Column(
            "exchange_account_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
        ),
    )

    op.add_column(
        "trade_proposals",
        sa.Column(
            "execution_status",
            sa.String(length=20),
            server_default=sa.text("'pending'"),
            nullable=False,
        ),
    )

    op.add_column(
        "trade_proposals",
        sa.Column(
            "executed_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
    )

    op.create_foreign_key(
        "fk_trade_proposals_exchange_account_id",
        "trade_proposals",
        "exchange_accounts",
        ["exchange_account_id"],
        ["id"],
        ondelete="RESTRICT",
    )

    op.create_check_constraint(
        "ck_trade_proposals_execution_status",
        "trade_proposals",
        "execution_status IN ('pending', 'executed')",
    )

    op.create_index(
        "ix_trade_proposals_exchange_account_id",
        "trade_proposals",
        ["exchange_account_id"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_trade_proposals_exchange_account_id",
        table_name="trade_proposals",
    )

    op.drop_constraint(
        "ck_trade_proposals_execution_status",
        "trade_proposals",
        type_="check",
    )

    op.drop_constraint(
        "fk_trade_proposals_exchange_account_id",
        "trade_proposals",
        type_="foreignkey",
    )

    op.drop_column("trade_proposals", "executed_at")
    op.drop_column("trade_proposals", "execution_status")
    op.drop_column("trade_proposals", "exchange_account_id")
