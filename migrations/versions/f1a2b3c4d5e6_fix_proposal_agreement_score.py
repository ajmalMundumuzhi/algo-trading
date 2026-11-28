
from alembic import op


revision = "f1a2b3c4d5e6"
down_revision = "e8f9a1b2c3d4"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_constraint(
        "ck_trade_proposals_agreement_score",
        "trade_proposals",
        type_="check",
    )

    op.create_check_constraint(
        "ck_trade_proposals_agreement_score",
        "trade_proposals",
        "agreement_score >= 0 AND agreement_score <= 100",
    )


def downgrade() -> None:
    op.drop_constraint(
        "ck_trade_proposals_agreement_score",
        "trade_proposals",
        type_="check",
    )

    op.create_check_constraint(
        "ck_trade_proposals_agreement_score",
        "trade_proposals",
        "agreement_score >= 0 AND agreement_score <= 1",
    )
