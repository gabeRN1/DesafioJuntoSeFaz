"""Testes do seed do catálogo: dados válidos e execução repetível."""
import pytest
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.core.database import Base
from app.models.product import Product
from scripts.seed_products import GAMES, seed


@pytest.fixture
def db():
    engine = create_engine("sqlite://", poolclass=StaticPool)
    Base.metadata.create_all(engine)
    with Session(engine, expire_on_commit=False) as session:
        yield session


def count(db) -> int:
    return db.scalar(select(func.count()).select_from(Product))


def test_seed_data_is_valid():
    ids = [game["id"] for game in GAMES]
    assert len(ids) == len(set(ids))  # ids únicos
    for game in GAMES:
        assert isinstance(game["amount"], int) and game["amount"] > 0  # centavos
        assert game["name"] and game["genre"] and game["description"]
        assert len(game["description"]) <= 500
        assert game["cover_url"].startswith("https://")


def test_seed_creates_then_is_idempotent(db):
    assert seed(db) == (len(GAMES), 0)
    assert count(db) == len(GAMES)

    assert seed(db) == (0, len(GAMES))  # rodar de novo não duplica nada
    assert count(db) == len(GAMES)


def test_seed_restores_price_but_keeps_inactive_games_off_sale(db):
    seed(db)
    product = db.get(Product, "hades")
    product.amount = 1
    product.active = False
    db.commit()

    seed(db)

    product = db.get(Product, "hades")
    assert product.amount == next(g["amount"] for g in GAMES if g["id"] == "hades")
    assert product.active is False
