from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import Connection, create_engine, inspect
from sqlalchemy.orm import Session, sessionmaker

from core.config import DatabaseSettings

SessionLocal = sessionmaker(autoflush=False)


def init_db(settings: DatabaseSettings) -> None:
    """Подключается к PostgreSQL и доводит таблицы до текущей версии."""
    engine = create_engine(settings.url, pool_pre_ping=True)
    with engine.begin() as connection:
        migrate(connection)
    SessionLocal.configure(bind=engine)


def migrate(connection: Connection) -> None:
    config = Config()
    config.set_main_option('script_location', str(Path(__file__).parent / 'migrations'))
    config.attributes['connection'] = connection

    tables = inspect(connection).get_table_names()
    if 'accounts' in tables and 'alembic_version' not in tables:  # база создана до появления миграций
        command.stamp(config, '0001')
    command.upgrade(config, 'head')


@contextmanager
def get_db() -> Generator[Session, None, None]:
    session = SessionLocal()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
