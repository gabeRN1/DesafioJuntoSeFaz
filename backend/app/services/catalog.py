"""Catálogo de jogos, guardado no banco. É daqui que sai o valor cobrado: nunca do cliente."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import ProductNotFound
from app.models.product import Product


class CatalogService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def list_products(self) -> list[Product]:
        """Jogos à venda (só os ativos), em ordem alfabética."""
        return list(
            self.db.scalars(
                select(Product).where(Product.active.is_(True)).order_by(Product.name)
            ).all()
        )

    def get_product(self, product_id: str) -> Product:
        """Busca um jogo à venda pelo id. Inexistente ou inativo: ProductNotFound."""
        product = self.db.scalar(
            select(Product).where(Product.id == product_id, Product.active.is_(True))
        )
        if product is None:
            raise ProductNotFound()
        return product
