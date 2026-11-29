"""Catálogo fixo de produtos. É daqui que sai o valor cobrado: nunca do cliente."""
from dataclasses import dataclass

from app.core.errors import ProductNotFound


@dataclass(frozen=True, slots=True)
class Product:
    id: str
    name: str
    description: str
    amount: int  # centavos


_PRODUCTS = (
    Product(
        id="ebook-python",
        name="E-book: Python para Iniciantes",
        description="Guia prático com exercícios para dar os primeiros passos em Python.",
        amount=1990,
    ),
    Product(
        id="curso-fastapi",
        name="Curso: APIs com FastAPI",
        description="Videoaulas para construir e publicar uma API completa.",
        amount=4990,
    ),
    Product(
        id="template-dashboard",
        name="Template: Dashboard React",
        description="Modelo de painel administrativo pronto para personalizar.",
        amount=2990,
    ),
)

_BY_ID = {product.id: product for product in _PRODUCTS}


def list_products() -> list[Product]:
    """Todos os produtos, na ordem de exibição."""
    return list(_PRODUCTS)


def get_product(product_id: str) -> Product:
    """Busca um produto pelo id ou lança ProductNotFound."""
    product = _BY_ID.get(product_id)
    if product is None:
        raise ProductNotFound()
    return product