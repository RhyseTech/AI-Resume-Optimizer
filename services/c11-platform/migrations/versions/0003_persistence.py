"""Persist jobs, parsed artifacts, and component results."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0003_persistence"
down_revision = "0002_auth"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table("resumes", sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True), sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=True), sa.Column("storage_key", sa.String(512), nullable=True), sa.Column("resume_json", postgresql.JSONB, nullable=True), sa.Column("raw_text", sa.Text, nullable=True), sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False))
    op.create_index("ix_resumes_user_id", "resumes", ["user_id"])
    op.create_table("job_descriptions", sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True), sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=True), sa.Column("jd_json", postgresql.JSONB, nullable=True), sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False))
    op.create_index("ix_job_descriptions_user_id", "job_descriptions", ["user_id"])
    op.create_table("job_executions", sa.Column("id", sa.String(50), primary_key=True), sa.Column("task_name", sa.String(255), nullable=False), sa.Column("status", sa.String(32), nullable=False), sa.Column("result", postgresql.JSONB, nullable=True), sa.Column("error", sa.Text, nullable=True), sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False), sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False))
    op.create_table("component_results", sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True), sa.Column("analysis_id", postgresql.UUID(as_uuid=True), nullable=False), sa.Column("component_name", sa.String(64), nullable=False), sa.Column("result_json", postgresql.JSONB, nullable=False), sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False))
    op.create_index("ix_component_results_analysis_id", "component_results", ["analysis_id"])


def downgrade() -> None:
    op.drop_index("ix_component_results_analysis_id", table_name="component_results")
    op.drop_table("component_results")
    op.drop_table("job_executions")
    op.drop_index("ix_job_descriptions_user_id", table_name="job_descriptions")
    op.drop_table("job_descriptions")
    op.drop_index("ix_resumes_user_id", table_name="resumes")
    op.drop_table("resumes")
