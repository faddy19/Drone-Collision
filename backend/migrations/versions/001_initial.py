"""Initial database schema

Revision ID: 001_initial
Revises:
Create Date: 2024-01-01

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = '001_initial'
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Users table
    op.create_table(
        'users',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('email', sa.String(255), unique=True, nullable=False, index=True),
        sa.Column('hashed_password', sa.String(255), nullable=True),
        sa.Column('full_name', sa.String(255), nullable=True),
        sa.Column('is_active', sa.Boolean(), default=True, nullable=False),
        sa.Column('is_superuser', sa.Boolean(), default=False, nullable=False),
        sa.Column('email_verified', sa.Boolean(), default=False, nullable=False),
        sa.Column('oidc_provider', sa.String(100), nullable=True),
        sa.Column('oidc_subject', sa.String(255), nullable=True),
        sa.Column('privacy_consent_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('marketing_consent', sa.Boolean(), default=False, nullable=False),
        sa.Column('preferences', postgresql.JSONB(), default={}, nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint('oidc_provider', 'oidc_subject', name='uq_user_oidc'),
    )

    # Organizations table
    op.create_table(
        'organizations',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('name', sa.String(255), nullable=False),
        sa.Column('slug', sa.String(100), unique=True, nullable=False, index=True),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('owner_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('users.id'), nullable=False),
        sa.Column('settings', postgresql.JSONB(), default={}, nullable=False),
        sa.Column('data_region', sa.String(50), default='eu-central-1', nullable=False),
        sa.Column('retention_days', sa.Integer(), default=730, nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=True),
    )

    # Roles table
    op.create_table(
        'roles',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('organization_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('organizations.id'), nullable=False),
        sa.Column('name', sa.String(100), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('permissions', postgresql.JSONB(), default=[], nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint('organization_id', 'name', name='uq_role_org_name'),
    )

    # Memberships table
    op.create_table(
        'memberships',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('user_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('users.id'), nullable=False),
        sa.Column('organization_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('organizations.id'), nullable=False),
        sa.Column('role', sa.Enum('owner', 'admin', 'editor', 'viewer', name='roletype'), nullable=False),
        sa.Column('custom_role_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('roles.id'), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint('user_id', 'organization_id', name='uq_membership_user_org'),
    )

    # Projects table
    op.create_table(
        'projects',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('organization_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('organizations.id'), nullable=False, index=True),
        sa.Column('name', sa.String(255), nullable=False),
        sa.Column('slug', sa.String(100), nullable=False, index=True),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('is_public', sa.Boolean(), default=False, nullable=False),
        sa.Column('settings', postgresql.JSONB(), default={}, nullable=False),
        sa.Column('run_count', sa.Integer(), default=0, nullable=False),
        sa.Column('artifact_count', sa.Integer(), default=0, nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=True),
    )

    # Runs table
    op.create_table(
        'runs',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('project_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('projects.id'), nullable=False, index=True),
        sa.Column('name', sa.String(255), nullable=True),
        sa.Column('run_id', sa.String(100), nullable=False, index=True),
        sa.Column('status', sa.Enum('pending', 'running', 'completed', 'failed', 'crashed', 'killed', name='runstatus'), nullable=False, index=True),
        sa.Column('started_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('finished_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('heartbeat_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('config', postgresql.JSONB(), default={}, nullable=False),
        sa.Column('summary', postgresql.JSONB(), default={}, nullable=False),
        sa.Column('notes', sa.Text(), nullable=True),
        sa.Column('git_commit', sa.String(40), nullable=True),
        sa.Column('git_branch', sa.String(255), nullable=True),
        sa.Column('git_repo', sa.String(500), nullable=True),
        sa.Column('git_dirty', sa.String(10), nullable=True),
        sa.Column('host', sa.String(255), nullable=True),
        sa.Column('username', sa.String(255), nullable=True),
        sa.Column('user_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('users.id'), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index('ix_runs_project_status', 'runs', ['project_id', 'status'])
    op.create_index('ix_runs_project_created', 'runs', ['project_id', 'created_at'])

    # Metrics table
    op.create_table(
        'metrics',
        sa.Column('id', sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column('run_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('runs.id', ondelete='CASCADE'), nullable=False, index=True),
        sa.Column('key', sa.String(255), nullable=False, index=True),
        sa.Column('value', sa.Float(), nullable=False),
        sa.Column('step', sa.Integer(), nullable=False, default=0),
        sa.Column('timestamp', sa.DateTime(timezone=True), nullable=False),
        sa.Column('epoch', sa.Integer(), nullable=True),
    )
    op.create_index('ix_metrics_run_key', 'metrics', ['run_id', 'key'])
    op.create_index('ix_metrics_run_key_step', 'metrics', ['run_id', 'key', 'step'])

    # Run tags table
    op.create_table(
        'run_tags',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('run_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('runs.id', ondelete='CASCADE'), nullable=False, index=True),
        sa.Column('key', sa.String(255), nullable=False),
        sa.Column('value', sa.String(500), nullable=True),
    )
    op.create_index('ix_run_tags_run_key', 'run_tags', ['run_id', 'key'])

    # Artifacts table
    op.create_table(
        'artifacts',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('project_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('projects.id'), nullable=False, index=True),
        sa.Column('name', sa.String(255), nullable=False),
        sa.Column('type', sa.String(50), default='other', nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('metadata', postgresql.JSONB(), default={}, nullable=False),
        sa.Column('latest_version', sa.Integer(), default=0, nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index('ix_artifacts_project_name', 'artifacts', ['project_id', 'name'], unique=True)
    op.create_index('ix_artifacts_project_type', 'artifacts', ['project_id', 'type'])

    # Artifact versions table
    op.create_table(
        'artifact_versions',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('artifact_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('artifacts.id', ondelete='CASCADE'), nullable=False, index=True),
        sa.Column('version', sa.Integer(), nullable=False),
        sa.Column('digest', sa.String(64), nullable=False, index=True),
        sa.Column('storage_uri', sa.String(1000), nullable=False),
        sa.Column('storage_backend', sa.String(50), default='minio', nullable=False),
        sa.Column('size_bytes', sa.BigInteger(), default=0, nullable=False),
        sa.Column('manifest', postgresql.JSONB(), default={}, nullable=False),
        sa.Column('metadata', postgresql.JSONB(), default={}, nullable=False),
        sa.Column('source_run_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('runs.id'), nullable=True),
        sa.Column('source_artifact_ids', postgresql.JSONB(), default=[], nullable=False),
        sa.Column('aliases', postgresql.JSONB(), default=[], nullable=False),
        sa.Column('created_by_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('users.id'), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index('ix_artifact_versions_artifact_version', 'artifact_versions', ['artifact_id', 'version'], unique=True)

    # Models table
    op.create_table(
        'models',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('project_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('projects.id'), nullable=False, index=True),
        sa.Column('name', sa.String(255), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('metadata', postgresql.JSONB(), default={}, nullable=False),
        sa.Column('tags', postgresql.JSONB(), default=[], nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index('ix_models_project_name', 'models', ['project_id', 'name'], unique=True)

    # Model versions table
    op.create_table(
        'model_versions',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('model_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('models.id', ondelete='CASCADE'), nullable=False, index=True),
        sa.Column('version', sa.String(50), nullable=False),
        sa.Column('artifact_version_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('artifact_versions.id'), nullable=False),
        sa.Column('stage', sa.Enum('none', 'staging', 'production', 'archived', name='modelstage'), nullable=False, index=True),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('metadata', postgresql.JSONB(), default={}, nullable=False),
        sa.Column('source_run_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('runs.id'), nullable=True),
        sa.Column('created_by_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('users.id'), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index('ix_model_versions_model_version', 'model_versions', ['model_id', 'version'], unique=True)
    op.create_index('ix_model_versions_stage', 'model_versions', ['model_id', 'stage'])

    # Model approvals table
    op.create_table(
        'model_approvals',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('model_version_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('model_versions.id', ondelete='CASCADE'), nullable=False, index=True),
        sa.Column('status', sa.Enum('pending', 'approved', 'rejected', name='approvalstatus'), nullable=False),
        sa.Column('requested_stage', sa.Enum('none', 'staging', 'production', 'archived', name='modelstage_approval'), nullable=False),
        sa.Column('comment', sa.Text(), nullable=True),
        sa.Column('requested_by_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('users.id'), nullable=False),
        sa.Column('reviewed_by_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('users.id'), nullable=True),
        sa.Column('reviewed_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    )

    # Audit logs table
    op.create_table(
        'audit_logs',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('timestamp', sa.DateTime(timezone=True), nullable=False, index=True),
        sa.Column('actor_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('users.id'), nullable=True),
        sa.Column('actor_type', sa.String(50), default='user', nullable=False),
        sa.Column('action', sa.String(100), nullable=False, index=True),
        sa.Column('object_type', sa.String(100), nullable=False, index=True),
        sa.Column('object_id', sa.String(100), nullable=True),
        sa.Column('organization_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('organizations.id'), nullable=True),
        sa.Column('project_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('projects.id'), nullable=True),
        sa.Column('details', postgresql.JSONB(), default={}, nullable=False),
        sa.Column('ip_address', sa.String(45), nullable=True),
        sa.Column('user_agent', sa.String(500), nullable=True),
        sa.Column('request_id', sa.String(100), nullable=True),
    )
    op.create_index('ix_audit_logs_org_timestamp', 'audit_logs', ['organization_id', 'timestamp'])
    op.create_index('ix_audit_logs_actor_timestamp', 'audit_logs', ['actor_id', 'timestamp'])
    op.create_index('ix_audit_logs_object', 'audit_logs', ['object_type', 'object_id'])

    # Agent runs table
    op.create_table(
        'agent_runs',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('started_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('finished_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('agent_name', sa.String(100), nullable=False, index=True),
        sa.Column('agent_version', sa.String(50), nullable=True),
        sa.Column('status', sa.String(50), default='running', nullable=False),
        sa.Column('input_data', postgresql.JSONB(), default={}, nullable=False),
        sa.Column('output_data', postgresql.JSONB(), nullable=True),
        sa.Column('tool_calls', postgresql.JSONB(), default=[], nullable=False),
        sa.Column('prompts', postgresql.JSONB(), default=[], nullable=False),
        sa.Column('responses', postgresql.JSONB(), default=[], nullable=False),
        sa.Column('input_tokens', sa.Integer(), default=0, nullable=False),
        sa.Column('output_tokens', sa.Integer(), default=0, nullable=False),
        sa.Column('error_message', sa.Text(), nullable=True),
        sa.Column('error_traceback', sa.Text(), nullable=True),
        sa.Column('organization_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('organizations.id'), nullable=True),
        sa.Column('project_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('projects.id'), nullable=True),
        sa.Column('triggered_by_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('users.id'), nullable=True),
        sa.Column('parent_run_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('agent_runs.id'), nullable=True),
    )
    op.create_index('ix_agent_runs_agent_started', 'agent_runs', ['agent_name', 'started_at'])
    op.create_index('ix_agent_runs_org_started', 'agent_runs', ['organization_id', 'started_at'])

    # Data export requests table
    op.create_table(
        'data_export_requests',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('user_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('users.id'), nullable=False, index=True),
        sa.Column('status', sa.Enum('pending', 'processing', 'completed', 'failed', 'expired', name='exportstatus'), nullable=False),
        sa.Column('scope', postgresql.JSONB(), default={}, nullable=False),
        sa.Column('download_url', sa.String(1000), nullable=True),
        sa.Column('download_expires_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('started_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('completed_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('error_message', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    )

    # Retention policies table
    op.create_table(
        'retention_policies',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('organization_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('organizations.id'), nullable=False, index=True),
        sa.Column('name', sa.String(255), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('object_type', sa.String(100), nullable=False),
        sa.Column('retention_days', sa.Integer(), nullable=False),
        sa.Column('delete_after_retention', sa.String(10), default='true', nullable=False),
        sa.Column('is_active', sa.String(10), default='true', nullable=False),
        sa.Column('last_run_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('items_processed', sa.Integer(), default=0, nullable=False),
        sa.Column('items_deleted', sa.Integer(), default=0, nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index('ix_retention_policies_org_type', 'retention_policies', ['organization_id', 'object_type'])

    # Data deletion requests table
    op.create_table(
        'data_deletion_requests',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('user_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('users.id'), nullable=False, index=True),
        sa.Column('status', sa.Enum('pending', 'processing', 'completed', 'failed', 'expired', name='exportstatus_del'), nullable=False),
        sa.Column('scope', postgresql.JSONB(), default={}, nullable=False),
        sa.Column('confirmed_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('confirmation_code', sa.String(100), nullable=True),
        sa.Column('started_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('completed_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('items_deleted', postgresql.JSONB(), default={}, nullable=False),
        sa.Column('error_message', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    )


def downgrade() -> None:
    op.drop_table('data_deletion_requests')
    op.drop_table('retention_policies')
    op.drop_table('data_export_requests')
    op.drop_table('agent_runs')
    op.drop_table('audit_logs')
    op.drop_table('model_approvals')
    op.drop_table('model_versions')
    op.drop_table('models')
    op.drop_table('artifact_versions')
    op.drop_table('artifacts')
    op.drop_table('run_tags')
    op.drop_table('metrics')
    op.drop_table('runs')
    op.drop_table('projects')
    op.drop_table('memberships')
    op.drop_table('roles')
    op.drop_table('organizations')
    op.drop_table('users')

    # Drop enums
    op.execute('DROP TYPE IF EXISTS roletype')
    op.execute('DROP TYPE IF EXISTS runstatus')
    op.execute('DROP TYPE IF EXISTS modelstage')
    op.execute('DROP TYPE IF EXISTS modelstage_approval')
    op.execute('DROP TYPE IF EXISTS approvalstatus')
    op.execute('DROP TYPE IF EXISTS exportstatus')
    op.execute('DROP TYPE IF EXISTS exportstatus_del')
