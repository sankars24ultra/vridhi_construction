from alembic import op
import sqlalchemy as sa
from app.models import HandoverRecord

revision = "0032_handover_records"
down_revision = "0031_diary_completion"
branch_labels = None
depends_on = None


def upgrade() -> None:
    HandoverRecord.__table__.create(bind=op.get_bind(), checkfirst=True)
    users = sa.table("users", sa.column("id", sa.Uuid()), sa.column("username", sa.String()), sa.column("global_access", sa.Boolean()), sa.column("global_permissions", sa.JSON()))
    connection = op.get_bind()
    for user in connection.execute(sa.select(users.c.id, users.c.global_permissions).where(users.c.username == "administrator", users.c.global_access.is_(True))):
        permissions = dict(user.global_permissions or {})
        if "handover" not in permissions:
            permissions["handover"] = {"access": "allow", "read": {"export_report": True}, "write": {"mode": "all", "actions": {}}}
            connection.execute(users.update().where(users.c.id == user.id).values(global_permissions=permissions))


def downgrade() -> None:
    HandoverRecord.__table__.drop(bind=op.get_bind(), checkfirst=True)