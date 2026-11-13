import sqlalchemy as sa
from alembic import op

revision = "mock_freelancer_40"
down_revision = "hosting_contract_39"
branch_labels = None
depends_on = None


def upgrade():
    op.alter_column("mock_sites", "freelancer_id", existing_type=sa.Integer(), nullable=True)


def downgrade():
    op.alter_column("mock_sites", "freelancer_id", existing_type=sa.Integer(), nullable=False)
