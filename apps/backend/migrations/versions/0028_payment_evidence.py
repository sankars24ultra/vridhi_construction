from alembic import op
from app.models import PaymentEvidence

revision = "0028_payment_evidence"
down_revision = "0027_site_diary"
branch_labels = None
depends_on = None


def upgrade() -> None:
    PaymentEvidence.__table__.create(bind=op.get_bind(), checkfirst=True)


def downgrade() -> None:
    PaymentEvidence.__table__.drop(bind=op.get_bind(), checkfirst=True)