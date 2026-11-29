"""Processamento idempotente de eventos de webhook do Asaas."""
import logging
import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.gateways.asaas import map_status
from app.models.payment import Payment, PaymentStatus
from app.models.webhook_event import WebhookEvent
from app.schemas.webhooks import AsaasWebhookPayload, AsaasWebhookPayment

logger = logging.getLogger("app.webhook_service")

S = PaymentStatus

# Para onde cada status pode ir. O Asaas entrega "pelo menos uma vez" e sem garantia de
# ordem: um evento atrasado de "pendente" não pode desfazer um pagamento já aprovado.
ALLOWED_TRANSITIONS: dict[PaymentStatus, set[PaymentStatus]] = {
    S.PENDING: {S.APPROVED, S.EXPIRED, S.CANCELED, S.REFUNDED, S.DECLINED},
    S.EXPIRED: {S.PENDING, S.APPROVED, S.CANCELED, S.REFUNDED},  # Pix pago depois do vencimento
    S.CANCELED: {S.PENDING},  # PAYMENT_RESTORED
    S.APPROVED: {S.REFUNDED},
    S.REFUNDED: set(),
    S.DECLINED: set(),
    S.FAILED: set(),
}


class WebhookService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def process_asaas_event(
        self, payload: AsaasWebhookPayload, raw_body: dict[str, Any]
    ) -> bool:
        """Processa um evento do Asaas uma única vez.

        Devolve True se o evento foi aplicado agora e False se já havia sido processado.
        """
        already_processed = self.db.scalar(
            select(WebhookEvent.id).where(WebhookEvent.event_id == payload.id)
        )
        if already_processed is not None:
            return False

        self.db.add(
            WebhookEvent(
                event_id=payload.id,
                event_type=payload.event,
                gateway_payment_id=payload.payment.id if payload.payment else None,
            )
        )
        try:
            self.db.flush()  # o UNIQUE do event_id decide a corrida entre dois envios iguais
        except IntegrityError:
            self.db.rollback()
            return False

        if payload.payment is not None:
            self._apply_payment_update(payload, raw_body)

        self.db.commit()  # evento e pagamento mudam juntos, ou nenhum dos dois
        return True

    def _apply_payment_update(
        self, payload: AsaasWebhookPayload, raw_body: dict[str, Any]
    ) -> None:
        assert payload.payment is not None
        gateway_payment = payload.payment
        payment = self._find_payment(gateway_payment)
        if payment is None:
            logger.info(
                "Webhook %s (%s) ignorado: cobrança %s não encontrada localmente.",
                payload.id,
                payload.event,
                gateway_payment.id,
            )
            return

        # O webhook pode chegar antes de gravarmos o id do gateway (ou depois de um timeout
        # na criação): achamos pelo external_reference e adotamos o id.
        adopting = payment.gateway_payment_id is None
        if adopting:
            payment.gateway_payment_id = gateway_payment.id

        new_status = self._resolve_status(payload.event, gateway_payment.status)
        if new_status is None or new_status == payment.status:
            return
        if not adopting and new_status not in ALLOWED_TRANSITIONS[payment.status]:
            logger.info(
                "Webhook %s ignorado: %s -> %s não é uma transição válida.",
                payload.id,
                payment.status,
                new_status,
            )
            return

        payment.status = new_status
        payment.gateway_raw_response = raw_body

    def _find_payment(self, gateway_payment: AsaasWebhookPayment) -> Payment | None:
        """Acha pelo id do gateway; se não, pelo external_reference (o nosso id)."""
        payment = self.db.scalar(
            select(Payment).where(Payment.gateway_payment_id == gateway_payment.id)
        )
        if payment is not None or not gateway_payment.external_reference:
            return payment
        try:
            payment = self.db.get(Payment, uuid.UUID(gateway_payment.external_reference))
        except ValueError:
            return None
        if payment is not None and payment.gateway_payment_id not in (None, gateway_payment.id):
            return None  # o nosso pagamento já aponta para outra cobrança
        return payment

    @staticmethod
    def _resolve_status(event_type: str, gateway_status: str | None) -> PaymentStatus | None:
        """PAYMENT_DELETED cancela. Sem status no evento, não há o que atualizar."""
        if event_type == "PAYMENT_DELETED":
            return PaymentStatus.CANCELED
        if gateway_status is None:
            return None
        return map_status(gateway_status)
