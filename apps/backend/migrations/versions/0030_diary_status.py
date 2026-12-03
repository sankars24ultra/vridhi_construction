from alembic import op
import sqlalchemy as sa

revision = "0030_diary_status"
down_revision = "0029_diary_assignments"
branch_labels = None
depends_on = None


def upgrade() -> None:
    columns = {column["name"] for column in sa.inspect(op.get_bind()).get_columns("site_diary_entries")}
    if "status" not in columns:
        op.add_column("site_diary_entries", sa.Column("status", sa.String(24), nullable=True))
        op.alter_column("site_diary_entries", "status", server_default="Not Started")


def downgrade() -> None:
    op.drop_column("site_diary_entries", "status")