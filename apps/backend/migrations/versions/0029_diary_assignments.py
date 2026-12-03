from alembic import op
import sqlalchemy as sa

revision = "0029_diary_assignments"
down_revision = "0028_payment_evidence"
branch_labels = None
depends_on = None


def upgrade() -> None:
    columns = {column["name"] for column in sa.inspect(op.get_bind()).get_columns("site_diary_entries")}
    if "worker_name" not in columns:
        op.add_column("site_diary_entries", sa.Column("worker_name", sa.String(160), nullable=True))
    if "target_date" not in columns:
        op.add_column("site_diary_entries", sa.Column("target_date", sa.Date(), nullable=True))
    if "version" not in columns:
        op.add_column("site_diary_entries", sa.Column("version", sa.Integer(), nullable=False, server_default="1"))


def downgrade() -> None:
    op.drop_column("site_diary_entries", "version")
    op.drop_column("site_diary_entries", "target_date")
    op.drop_column("site_diary_entries", "worker_name")