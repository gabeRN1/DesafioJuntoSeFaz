"""Rotas de operação. Apenas a conta de administração alcança estas rotas."""
from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.core.deps import CurrentAdmin, get_payment_service
from app.schemas.payment import PaymentListOut, PaymentOut
from app.services.payment_service import PaymentService

router = APIRouter(prefix="/admin", tags=["admin"])

ServiceDep = Annotated[PaymentService, Depends(get_payment_service)]


@router.get("/payments", response_model=PaymentListOut)
def list_all_payments(
    admin: CurrentAdmin,
    service: ServiceDep,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=50)] = 20,
) -> PaymentListOut:
    """Pagamentos de todos os clientes, do mais recente para o mais antigo.

    É a fila de trabalho da operação: dá para achar a cobrança e decidir sobre ela
    (baixar, cancelar ou estornar).
    """
    items, total = service.list_all_payments(page, page_size)
    return PaymentListOut(
        items=[PaymentOut.model_validate(p) for p in items],
        total=total,
        page=page,
        page_size=page_size,
    )
