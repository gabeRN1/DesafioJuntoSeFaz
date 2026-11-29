"""Testes do catálogo de jogos guardado no banco."""
import pytest
from sqlalchemy import create_engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.core.database import Base
from app.core.errors import ProductNotFound
from app.models.product import Product
from app.services.catalog import CatalogService
from tests.fakes import seed_test_products


@pytest.fixture
def db():
    engine = create_engine("sqlite://", poolclass=StaticPool)
    Base.metadata.create_all(engine)
    with Session(engine, expire_on_commit=False) as session:
        seed_test_products(session)
        yield session


def test_list_returns_only_active_products_sorted_by_name(db):
    products = CatalogService(db).list_products()
    assert [p.id for p in products] == ["celeste", "hades"]
    assert all(isinstance(p.amount, int) and p.amount > 0 for p in products)  # centavos


def test_get_product_returns_server_side_price(db):
    product = CatalogService(db).get_product("hades")
    assert product.amount == 5990
    assert product.currency == "BRL"
    assert product.platform == "PC"


def test_unknown_product_raises(db):
    with pytest.raises(ProductNotFound):
        CatalogService(db).get_product("nao-existe")


def test_inactive_product_is_treated_as_not_found(db):
    with pytest.raises(ProductNotFound):
        CatalogService(db).get_product("jogo-inativo")


def test_database_rejects_non_positive_amount(db):
    db.add(Product(id="gratis", name="Grátis", description="x", amount=0, genre="Teste"))
    with pytest.raises(IntegrityError):
        db.commit()
