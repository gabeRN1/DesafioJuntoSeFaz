"""Rotas do catálogo. Só recebem e respondem: a regra está no CatalogService."""
from typing import Annotated

from fastapi import APIRouter, Depends, Path

from app.core.deps import get_catalog_service
from app.schemas.products import ProductOut
from app.services.catalog import CatalogService

router = APIRouter(prefix="/products", tags=["products"])

CatalogDep = Annotated[CatalogService, Depends(get_catalog_service)]


@router.get("", response_model=list[ProductOut])
def list_products(service: CatalogDep) -> list[ProductOut]:
    """Lista os jogos à venda (preços em centavos)."""
    return [ProductOut.model_validate(p) for p in service.list_products()]


@router.get("/{product_id}", response_model=ProductOut)
def get_product(
    product_id: Annotated[str, Path(min_length=1, max_length=50)],
    service: CatalogDep,
) -> ProductOut:
    """Detalhe de um jogo. Inexistente ou fora de venda: 404."""
    return ProductOut.model_validate(service.get_product(product_id))
