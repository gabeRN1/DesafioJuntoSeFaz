"""Rotas de pagamento. Só recebem e respondem: a regra de negócio está no service."""
import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Header, Query, Request

from app.core.config import get_settings
from app.core.deps import CurrentAdmin, CurrentUser, get_payment_service
from app.core.rate_limit import limiter
from app.schemas.payment import (
    PaymentCreate,
    PaymentDetailOut,
    PaymentListOut,
    PaymentOut,
    PixOut,
)
from app.services.payment_service import PaymentResult, PaymentService

router = APIRouter(prefix="/payments", tags=["payments"])

ServiceDep = Annotated[PaymentService, Depends(get_payment_service)]

# Header "Idempotency-Key": o front gera um UUID por tentativa de checkout.
IdempotencyKey = Annotated[
    str | None,
    Header(
        min_length=8,
        max_length=64,
        pattern=r"^[A-Za-z0-9_-]+$",
        description="Repetir a mesma chave não cobra de novo.",
    ),
]


def _to_detail(result: PaymentResult) -> PaymentDetailOut:
    """Monta a resposta: dados do pagamento + Pix (se houver). Sem CPF nem resposta crua."""
    pix = None
    if result.pix is not None:
        pix = PixOut(
            image_base64=result.pix.image_base64,
            copy_paste=result.pix.copy_paste,
            expiration_date=result.pix.expiration_date,
        )
    base = PaymentOut.model_validate(result.payment)
    return PaymentDetailOut(**base.model_dump(), pix=pix)


@router.post("", response_model=PaymentDetailOut, status_code=201)
@limiter.limit(lambda: get_settings().rate_limit_payments)
def create_payment(
    request: Request,  # exigido pelo slowapi para identificar o IP
    data: PaymentCreate,
    user: CurrentUser,
    service: ServiceDep,
    idempotency_key: IdempotencyKey = None,
) -> PaymentDetailOut:
    """Cria um pagamento. O valor vem do catálogo do servidor, nunca do cliente."""
    return _to_detail(service.create_payment(data, user.id, idempotency_key))


@router.get("", response_model=PaymentListOut)
def list_payments(
    user: CurrentUser,
    service: ServiceDep,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=50)] = 10,
) -> PaymentListOut:
    """Histórico de pagamentos do usuário, do mais recente para o mais antigo."""
    items, total = service.list_payments(user.id, page, page_size)
    return PaymentListOut(
        items=[PaymentOut.model_validate(p) for p in items],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/{payment_id}", response_model=PaymentDetailOut)
def get_payment(
    payment_id: uuid.UUID,
    user: CurrentUser,
    service: ServiceDep,
) -> PaymentDetailOut:
    """Consulta um pagamento do usuário; se estiver pendente, reconsulta o gateway."""
    return _to_detail(service.get_payment(payment_id, user.id))


# Ações de operação. Só a conta de administração alcança estas rotas: o servidor
# confere a permissão, o front só mostra os botões.


@router.post("/{payment_id}/approve", response_model=PaymentDetailOut)
def approve_payment(
    payment_id: uuid.UUID,
    admin: CurrentAdmin,
    service: ServiceDep,
) -> PaymentDetailOut:
    """Baixa manual: marca a cobrança como recebida no gateway.

    No Asaas isso é o "confirmar recebimento em dinheiro". O gateway avisa o resto
    do sistema por webhook, que confirma o mesmo estado.
    """
    return _to_detail(service.approve_payment(payment_id))


@router.post("/{payment_id}/cancel", response_model=PaymentDetailOut)
def cancel_payment(
    payment_id: uuid.UUID,
    admin: CurrentAdmin,
    service: ServiceDep,
) -> PaymentDetailOut:
    """Cancela a cobrança no gateway."""
    return _to_detail(service.cancel_payment(payment_id))


@router.post("/{payment_id}/refund", response_model=PaymentDetailOut)
def refund_payment(
    payment_id: uuid.UUID,
    admin: CurrentAdmin,
    service: ServiceDep,
) -> PaymentDetailOut:
    """Estorna o valor recebido."""
    return _to_detail(service.refund_payment(payment_id))