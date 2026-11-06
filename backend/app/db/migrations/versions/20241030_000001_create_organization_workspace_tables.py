"""Create organization and workspace tables

Revision ID: 20241030_000001
Revises: 
Create Date: 2024-10-30 00:00:01.000000
"""

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = "20241030_000001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    if "organizations" not in inspector.get_table_names():
        op.create_table(
            "organizations",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("name", sa.String(length=255), nullable=False),
            sa.Column("slug", sa.String(length=100), nullable=False),
            sa.Column("description", sa.Text(), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.Column("updated_at", sa.DateTime(), nullable=False),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint("slug"),
        )
        op.create_index(op.f("ix_organizations_id"), "organizations", ["id"], unique=False)
        op.create_index(op.f("ix_organizations_slug"), "organizations", ["slug"], unique=False)

    inspector = sa.inspect(op.get_bind())
    if "workspaces" not in inspector.get_table_names():
        op.create_table(
            "workspaces",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("organization_id", sa.Integer(), nullable=False),
            sa.Column("name", sa.String(length=255), nullable=False),
            sa.Column("slug", sa.String(length=100), nullable=False),
            sa.Column("description", sa.Text(), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.Column("updated_at", sa.DateTime(), nullable=False),
            sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"]),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index(op.f("ix_workspaces_id"), "workspaces", ["id"], unique=False)
        op.create_index(op.f("ix_workspaces_organization_id"), "workspaces", ["organization_id"], unique=False)


def downgrade() -> None:
    # This baseline may adopt tables created before Alembic was introduced.
    # Leaving them intact prevents a downgrade from deleting existing data.
    pass
