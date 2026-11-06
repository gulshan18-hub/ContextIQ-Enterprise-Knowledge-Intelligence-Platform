from __future__ import annotations

from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text


def test_legacy_sqlite_users_receive_separate_organizations(tmp_path: Path) -> None:
    database_path = tmp_path / "legacy.db"
    engine = create_engine(f"sqlite:///{database_path.as_posix()}")
    with engine.begin() as connection:
        connection.exec_driver_sql(
            "CREATE TABLE organizations ("
            "id INTEGER PRIMARY KEY, name VARCHAR(255) NOT NULL, "
            "slug VARCHAR(100) NOT NULL UNIQUE, description TEXT, "
            "created_at DATETIME NOT NULL, updated_at DATETIME NOT NULL)"
        )
        connection.exec_driver_sql(
            "CREATE TABLE workspaces ("
            "id INTEGER PRIMARY KEY, organization_id INTEGER NOT NULL, "
            "name VARCHAR(255) NOT NULL, slug VARCHAR(100) NOT NULL, "
            "description TEXT, created_at DATETIME NOT NULL, updated_at DATETIME NOT NULL, "
            "FOREIGN KEY(organization_id) REFERENCES organizations (id))"
        )
        connection.exec_driver_sql(
            "CREATE TABLE users ("
            "id INTEGER PRIMARY KEY, email VARCHAR(255) NOT NULL UNIQUE, "
            "full_name VARCHAR(255) NOT NULL, password_hash VARCHAR(255) NOT NULL, "
            "is_active BOOLEAN NOT NULL, created_at DATETIME NOT NULL, updated_at DATETIME NOT NULL)"
        )
        connection.exec_driver_sql(
            "INSERT INTO users (id, email, full_name, password_hash, is_active, created_at, updated_at) "
            "VALUES (1, 'one@example.test', 'User One', 'hash-one', 1, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP), "
            "(2, 'two@example.test', 'User Two', 'hash-two', 1, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)"
        )

    backend_dir = Path(__file__).resolve().parents[1]
    config = Config(str(backend_dir / "alembic.ini"))
    config.attributes["connection"] = engine
    try:
        command.upgrade(config, "head")
        with engine.connect() as connection:
            user_count = connection.execute(text("SELECT COUNT(*) FROM users")).scalar_one()
            organization_count = connection.execute(
                text("SELECT COUNT(DISTINCT organization_id) FROM users")
            ).scalar_one()
            documents_exists = connection.execute(
                text(
                    "SELECT COUNT(*) FROM sqlite_master "
                    "WHERE type='table' AND name='documents'"
                )
            ).scalar_one()
    finally:
        engine.dispose()

    assert user_count == 2
    assert organization_count == 2
    assert documents_exists == 1
