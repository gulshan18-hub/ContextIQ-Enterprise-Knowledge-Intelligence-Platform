from pathlib import Path

from alembic import command
from alembic.config import Config

from app.db.session import engine


def upgrade_database() -> None:
    backend_dir = Path(__file__).resolve().parents[3]
    config = Config(str(backend_dir / "alembic.ini"))
    config.attributes["connection"] = engine
    command.upgrade(config, "head")
