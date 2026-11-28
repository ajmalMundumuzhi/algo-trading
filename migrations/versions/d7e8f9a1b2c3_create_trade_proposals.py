
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "d7e8f9a1b2c3"
down_revision = "a5262978bca2"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "trade_proposals",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("proposal_id", sa.String(length=100), nullable=False),
        sa.Column("symbol", sa.String(length=40), nullable=False),
        sa.Column("timeframe", sa.String(length=20), nullable=False),
        sa.Column("decision", sa.String(length=10), nullable=False),
        sa.Column("entry_price", sa.Numeric(30, 12), nullable=True),
        sa.Column("stop_loss", sa.Numeric(30, 12), nullable=True),
        sa.Column("take_profit", sa.Numeric(30, 12), nullable=True),
        sa.Column("strategy_id", sa.String(length=100), nullable=True),
        sa.Column("agreement_score", sa.Numeric(8, 6), nullable=False),
        sa.Column("supporting_agents", sa.JSON(), nullable=False),
        sa.Column("conflicting_agents", sa.JSON(), nullable=False),
        sa.Column("reasons", sa.JSON(), nullable=False),
        sa.Column("risks", sa.JSON(), nullable=False),
        sa.Column("evidence", sa.JSON(), nullable=False),
        sa.Column("human_approval_required", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("approval_status", sa.String(length=20), server_default=sa.text("'pending'"), nullable=False),
        sa.Column("risk_validation_status", sa.String(length=20), server_default=sa.text("'pending'"), nullable=False),
        sa.Column("risk_assessment", sa.JSON(), nullable=True),
        sa.Column("risk_assessed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("approved_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("rejected_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("rejected_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("approval_note", sa.String(length=1000), nullable=True),
        sa.Column("proposal_created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "decision IN ('BUY', 'SELL', 'HOLD')",
            name="ck_trade_proposals_decision",
        ),
        sa.CheckConstraint(
            "approval_status IN ('pending', 'approved', 'rejected')",
            name="ck_trade_proposals_approval_status",
        ),
        sa.CheckConstraint(
            "risk_validation_status IN ('pending', 'approved', 'rejected')",
            name="ck_trade_proposals_risk_status",
        ),
        sa.CheckConstraint(
            "agreement_score >= 0 AND agreement_score <= 1",
            name="ck_trade_proposals_agreement_score",
        ),
        sa.CheckConstraint(
            "entry_price IS NULL OR entry_price > 0",
            name="ck_trade_proposals_entry_price",
        ),
        sa.CheckConstraint(
            "stop_loss IS NULL OR stop_loss > 0",
            name="ck_trade_proposals_stop_loss",
        ),
        sa.CheckConstraint(
            "take_profit IS NULL OR take_profit > 0",
            name="ck_trade_proposals_take_profit",
        ),
        sa.ForeignKeyConstraint(
            ["approved_by"],
            ["users.id"],
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["rejected_by"],
            ["users.id"],
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("proposal_id"),
    )

    op.create_index(
        "ix_trade_proposals_proposal_id",
        "trade_proposals",
        ["proposal_id"],
        unique=True,
    )

    op.create_index(
        "ix_trade_proposals_symbol",
        "trade_proposals",
        ["symbol"],
    )

    op.create_index(
        "ix_trade_proposals_approval_status",
        "trade_proposals",
        ["approval_status"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_trade_proposals_approval_status",
        table_name="trade_proposals",
    )
    op.drop_index(
        "ix_trade_proposals_symbol",
        table_name="trade_proposals",
    )
    op.drop_index(
        "ix_trade_proposals_proposal_id",
        table_name="trade_proposals",
    )
    op.drop_table("trade_proposals")
