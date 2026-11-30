"""Conexão com o banco: engine, sessão e Base do SQLAchemy 2(síncrono)"""

from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import get_settings

settings = get_settings()

engine = create_engine(settings.database_url, **settings.database_engine_kwargs)

SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


class Base(DeclarativeBase):
    """Classe base de todos os models"""

def get_db() -> Generator[Session, None, None]:
    """Dependência do FastAPI: uma sessão por requisição, sempre fechada"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
