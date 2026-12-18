from pathlib import Path

from alembic import command
from alembic.config import Config

from .settings import settings


def upgrade_database() -> None:
    config_path = Path(__file__).resolve().parents[2] / "alembic.ini"
    config = Config(str(config_path))
    config.set_main_option("sqlalchemy.url", settings.database_url.replace("%", "%%"))
    command.upgrade(config, "head")
