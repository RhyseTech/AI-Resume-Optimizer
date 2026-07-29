"""Create Wave 0 shared data tables."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0001_wave0_foundation"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table("resume_analyses", sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True), sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False), sa.Column("resume_id", postgresql.UUID(as_uuid=True), nullable=False), sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False))
    op.create_index("ix_resume_analyses_user_id", "resume_analyses", ["user_id"])
    op.create_index("ix_resume_analyses_resume_id", "resume_analyses", ["resume_id"])
    op.create_table("rewrite_plans", sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True), sa.Column("analysis_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("resume_analyses.id"), nullable=False), sa.Column("plan_json", postgresql.JSONB, nullable=False), sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False))
    op.create_table("truth_constraints", sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True), sa.Column("rewrite_plan_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("rewrite_plans.id"), nullable=False), sa.Column("constraint_type", sa.String(64), nullable=False), sa.Column("target_field", sa.String(255), nullable=False), sa.Column("description", sa.Text, nullable=False), sa.Column("enforcement_level", sa.String(32), nullable=False))
    op.create_table("resume_versions", sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True), sa.Column("resume_id", postgresql.UUID(as_uuid=True), nullable=False), sa.Column("version_number", sa.Integer, nullable=False), sa.Column("content", postgresql.JSONB, nullable=False), sa.Column("ats_score", sa.Float), sa.Column("jd_match_score", sa.Float), sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False))


def downgrade() -> None:
    op.drop_table("resume_versions")
    op.drop_table("truth_constraints")
    op.drop_table("rewrite_plans")
    op.drop_index("ix_resume_analyses_resume_id", table_name="resume_analyses")
    op.drop_index("ix_resume_analyses_user_id", table_name="resume_analyses")
    op.drop_table("resume_analyses")
