from alembic import op
from app.models import SiteDiaryEntry

revision = "0027_site_diary"
down_revision = "0026_dashboard_permission"
branch_labels = None
depends_on = None


def upgrade() -> None:
    SiteDiaryEntry.__table__.create(bind=op.get_bind(), checkfirst=True)


def downgrade() -> None:
    SiteDiaryEntry.__table__.drop(bind=op.get_bind(), checkfirst=True)