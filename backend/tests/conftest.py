"""Ambiente dos testes: nunca toca no banco, no gateway nem nos segredos reais.

As variáveis são FORÇADAS (e não só "se faltar"), porque dentro do Docker o env_file já
injeta os valores reais, inclusive vazios (ex.: GATEWAY_WEBHOOK_TOKEN=), e o setdefault
os deixaria passar. Tudo é definido ANTES de qualquer import de app.*, porque o Settings
é lido no import.
"""
import os

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

os.environ["DATABASE_URL"] = "sqlite://"
os.environ["SECRET_KEY"] = "k" * 48
os.environ["GATEWAY_API_KEY"] = "chave-de-teste"
os.environ["GATEWAY_WEBHOOK_TOKEN"] = "w" * 40
os.environ["RATE_LIMIT_PAYMENTS"] = "3/minute"
os.environ["RATE_LIMIT_AUTH"] = "5/minute"
os.environ["CORS_ORIGINS"] = "http://localhost:5173"
os.environ["TRUSTED_PROXIES"] = ""


@pytest.fixture
def engine():
    """SQLite em memória, compartilhado entre as requisições do teste."""
    from app.core.database import Base

    engine = create_engine(
        "sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False}
    )
    Base.metadata.create_all(engine)
    yield engine
    engine.dispose()


@pytest.fixture
def db_session(engine):
    """Sessão para mexer direto no banco (promover conta, por exemplo)."""
    with Session(engine, expire_on_commit=False) as session:
        yield session
