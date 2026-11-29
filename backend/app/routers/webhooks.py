"""Webhook do Asaas. Só valida e responde: a regra está no WebhookService."""
from typing import Annotated, Any

from fastapi import APIRouter, Body, Depends
from pydantic import ValidationError

from app.core.deps import get_webhook_service, verify_webhook_token
from app.core.errors import InvalidWebhookPayload
from app.schemas.webhooks import AsaasWebhookPayload
from app.services.webhook_service import WebhookService

router = APIRouter(prefix="/webhooks", tags=["webhooks"])


@router.post("/asaas", dependencies=[Depends(verify_webhook_token)])
def asaas_webhook(
    body: Annotated[dict[str, Any], Body()],
    service: Annotated[WebhookService, Depends(get_webhook_service)],
) -> dict[str, bool]:
    """Recebe eventos de cobrança. Sempre 200 quando o evento é válido (inclusive repetido),
    senão o Asaas reenvia e, após falhas seguidas, pausa a fila. Sem login: a autenticação
    é o token no header asaas-access-token."""
    try:
        payload = AsaasWebhookPayload.model_validate(body)
    except ValidationError:
        raise InvalidWebhookPayload() from None
    service.process_asaas_event(payload, body)
    return {"received": True}
