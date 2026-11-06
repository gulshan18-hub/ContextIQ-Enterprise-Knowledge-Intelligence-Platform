"""Add tenant ownership and document storage tables."""

from datetime import datetime, timezone

from alembic import op
import sqlalchemy as sa

revision = "20241101_000002"
down_revision = "20241030_000001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    tables = set(inspector.get_table_names())

    if "users" not in tables:
        op.create_table(
            "users",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("email", sa.String(255), nullable=False),
            sa.Column("full_name", sa.String(255), nullable=False),
            sa.Column("password_hash", sa.String(255), nullable=False),
            sa.Column("organization_id", sa.Integer(), sa.ForeignKey("organizations.id"), nullable=False),
            sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.Column("updated_at", sa.DateTime(), nullable=False),
            sa.UniqueConstraint("email"),
        )
        op.create_index("ix_users_id", "users", ["id"])
        op.create_index("ix_users_email", "users", ["email"], unique=True)
        op.create_index("ix_users_organization_id", "users", ["organization_id"])
    elif "organization_id" not in {column["name"] for column in inspector.get_columns("users")}:
        with op.batch_alter_table("users") as batch:
            batch.add_column(
                sa.Column(
                    "organization_id",
                    sa.Integer(),
                    sa.ForeignKey(
                        "organizations.id",
                        name="fk_users_organization_id_organizations",
                    ),
                    nullable=True,
                )
            )
        users = bind.execute(
            sa.text("SELECT id, email, full_name FROM users ORDER BY id")
        ).mappings().all()
        for user in users:
            now = datetime.now(timezone.utc).replace(tzinfo=None)
            org_id = bind.execute(
                sa.insert(
                    sa.table(
                        "organizations",
                        sa.column("id"),
                        sa.column("name"),
                        sa.column("slug"),
                        sa.column("created_at", sa.DateTime()),
                        sa.column("updated_at", sa.DateTime()),
                    )
                )
                .values(
                    name=f"{user['full_name']}'s organization",
                    slug=f"legacy-user-{user['id']}",
                    created_at=now,
                    updated_at=now,
                )
                .returning(sa.column("id"))
            ).scalar_one()
            bind.execute(
                sa.text("UPDATE users SET organization_id = :org_id WHERE id = :user_id"),
                {"org_id": org_id, "user_id": user["id"]},
            )
        with op.batch_alter_table("users") as batch:
            batch.alter_column("organization_id", existing_type=sa.Integer(), nullable=False)

    user_indexes = {index["name"] for index in sa.inspect(bind).get_indexes("users")}
    if "ix_users_organization_id" not in user_indexes:
        op.create_index("ix_users_organization_id", "users", ["organization_id"])

    if "documents" not in tables:
        op.create_table(
            "documents",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("organization_id", sa.Integer(), sa.ForeignKey("organizations.id"), nullable=False),
            sa.Column("uploaded_by_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
            sa.Column("filename", sa.String(255), nullable=False),
            sa.Column("storage_key", sa.String(64), nullable=False, unique=True),
            sa.Column("media_type", sa.String(100), nullable=False),
            sa.Column("size_bytes", sa.Integer(), nullable=False),
            sa.Column("sha256", sa.String(64), nullable=False),
            sa.Column("status", sa.String(20), nullable=False, server_default="indexed"),
            sa.Column("created_at", sa.DateTime(), nullable=False),
        )
        op.create_index("ix_documents_id", "documents", ["id"])
        op.create_index("ix_documents_organization_id", "documents", ["organization_id"])
        op.create_index("ix_documents_uploaded_by_id", "documents", ["uploaded_by_id"])

    if "document_chunks" not in tables:
        op.create_table(
            "document_chunks",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("document_id", sa.Integer(), sa.ForeignKey("documents.id", ondelete="CASCADE"), nullable=False),
            sa.Column("organization_id", sa.Integer(), sa.ForeignKey("organizations.id"), nullable=False),
            sa.Column("chunk_index", sa.Integer(), nullable=False),
            sa.Column("content", sa.Text(), nullable=False),
            sa.Column("embedding", sa.JSON(), nullable=True),
        )
        op.create_index("ix_document_chunks_id", "document_chunks", ["id"])
        op.create_index("ix_document_chunks_document_id", "document_chunks", ["document_id"])
        op.create_index("ix_document_chunks_organization_id", "document_chunks", ["organization_id"])


def downgrade() -> None:
    op.drop_table("document_chunks")
    op.drop_table("documents")
