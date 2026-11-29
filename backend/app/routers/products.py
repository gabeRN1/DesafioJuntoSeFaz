"""Rota do catálogo. Só recebe e responde: a lista vem do service/catalog."""
from fastapi import APIRouter

from app.schemas.payment import ProductOut
from app.services.catalog import list_products

router = APIRouter(prefix="/products", tags=["products"])


@router.get("", response_model=list[ProductOut])
def get_products() -> list[ProductOut]:
    """Lista os produtos à venda (preços em centavos)."""
    return [
        ProductOut(id=p.id, name=p.name, description=p.description, amount=p.amount)
        for p in list_products()
    ]
