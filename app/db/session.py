from collections.abc import Generator
from contextlib import contextmanager

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from core.config import DatabaseSettings
from models import Base

SessionLocal = sessionmaker(autoflush=False)


def init_db(settings: DatabaseSettings) -> None:
    """Подключается к PostgreSQL и создаёт недостающие таблицы."""
    engine = create_engine(settings.url, pool_pre_ping=True)
    Base.metadata.create_all(engine)
    SessionLocal.configure(bind=engine)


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
