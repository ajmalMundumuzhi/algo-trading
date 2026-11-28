
from alembic import op


revision = "e8f9a1b2c3d4"
down_revision = "d7e8f9a1b2c3"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_constraint(
        "trade_proposals_proposal_id_key",
        "trade_proposals",
        type_="unique",
    )


def downgrade() -> None:
    op.create_unique_constraint(
        "trade_proposals_proposal_id_key",
        "trade_proposals",
        ["proposal_id"],
    )
