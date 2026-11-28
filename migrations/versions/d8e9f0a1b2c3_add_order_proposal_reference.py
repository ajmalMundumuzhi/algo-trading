
from alembic import op
import sqlalchemy as sa


revision = "d8e9f0a1b2c3"
down_revision = "c7d8e9f0a1b2"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "orders",
        sa.Column(
            "trade_proposal_id",
            sa.String(length=100),
            nullable=True,
        ),
    )

    op.create_foreign_key(
        "fk_orders_trade_proposal_id",
        "orders",
        "trade_proposals",
        ["trade_proposal_id"],
        ["proposal_id"],
        ondelete="RESTRICT",
    )

    op.create_unique_constraint(
        "uq_orders_trade_proposal_id",
        "orders",
        ["trade_proposal_id"],
    )

    op.create_index(
        "ix_orders_trade_proposal_id",
        "orders",
        ["trade_proposal_id"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_orders_trade_proposal_id",
        table_name="orders",
    )

    op.drop_constraint(
        "uq_orders_trade_proposal_id",
        "orders",
        type_="unique",
    )

    op.drop_constraint(
        "fk_orders_trade_proposal_id",
        "orders",
        type_="foreignkey",
    )

    op.drop_column(
        "orders",
        "trade_proposal_id",
    )
