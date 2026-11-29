"""Testes do catálogo fixo de produtos."""
import pytest

from app.core.errors import ProductNotFound
from app.services.catalog import get_product, list_products


def test_catalog_has_three_valid_products():
    products = list_products()
    assert len(products) == 3
    assert len({p.id for p in products}) == 3  # ids únicos
    assert all(isinstance(p.amount, int) and p.amount > 0 for p in products)  # centavos


def test_get_product_returns_server_side_price():
    assert get_product("ebook-python").amount == 1990


def test_unknown_product_raises():
    with pytest.raises(ProductNotFound):
        get_product("nao-existe")