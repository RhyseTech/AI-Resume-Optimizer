"""Add resume_versions table (version history and rollback support)."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0004_resume_versions"
down_revision = "0003_persistence"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "resume_versions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("resume_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("version_number", sa.Integer, nullable=False),
        sa.Column("content", postgresql.JSONB, nullable=False),
        sa.Column("ats_score", sa.Float, nullable=True),
        sa.Column("jd_match_score", sa.Float, nullable=True),
        sa.Column("rewrite_job_id", sa.String(50), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )
    op.create_index("ix_resume_versions_resume_id", "resume_versions", ["resume_id"])
    op.create_unique_constraint(
        "uq_resume_versions_resume_version",
        "resume_versions",
        ["resume_id", "version_number"],
    )


def downgrade() -> None:
    op.drop_constraint(
        "uq_resume_versions_resume_version",
        "resume_versions",
        type_="unique",
    )
    op.drop_index("ix_resume_versions_resume_id", table_name="resume_versions")
    op.drop_table("resume_versions")
