from alembic import op
import sqlalchemy as sa

revision = "0031_diary_completion"
down_revision = "0030_diary_status"
branch_labels = None
depends_on = None


def upgrade() -> None:
    columns = {column["name"] for column in sa.inspect(op.get_bind()).get_columns("site_diary_entries")}
    if "completed_at" not in columns:
        op.add_column("site_diary_entries", sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    op.drop_column("site_diary_entries", "completed_at")