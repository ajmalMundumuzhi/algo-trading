
from alembic import op
import sqlalchemy as sa


revision = "c7d8e9f0a1b2"
down_revision = "b2c3d4e5f6a7"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "trade_proposals",
        sa.Column(
            "expires_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
    )

    op.execute(
        """
        UPDATE trade_proposals
        SET expires_at = proposal_created_at + INTERVAL '30 minutes'
        WHERE expires_at IS NULL
        """
    )

    op.alter_column(
        "trade_proposals",
        "expires_at",
        existing_type=sa.DateTime(timezone=True),
        nullable=False,
    )

    op.drop_constraint(
        "ck_trade_proposals_approval_status",
        "trade_proposals",
        type_="check",
    )

    op.create_check_constraint(
        "ck_trade_proposals_approval_status",
        "trade_proposals",
        "approval_status IN ('pending', 'approved', 'rejected', 'expired')",
    )

    op.create_index(
        "ix_trade_proposals_expires_at",
        "trade_proposals",
        ["expires_at"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_trade_proposals_expires_at",
        table_name="trade_proposals",
    )

    op.drop_constraint(
        "ck_trade_proposals_approval_status",
        "trade_proposals",
        type_="check",
    )

    op.create_check_constraint(
        "ck_trade_proposals_approval_status",
        "trade_proposals",
        "approval_status IN ('pending', 'approved', 'rejected')",
    )

    op.drop_column("trade_proposals", "expires_at")
