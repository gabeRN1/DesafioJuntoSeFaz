"""Regra de negócio dos pagamentos: orquestra catálogo, banco e gateway."""
import logging
import uuid
from dataclasses import dataclass

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import GatewayError, PaymentNotFound
from app.gateways.base import GatewayPaymentRequest, PaymentGateway, PixQrCode
from app.models.payment import Payment, PaymentMethod, PaymentStatus
from app.schemas.payment import PaymentCreate
from app.services.catalog import get_product

logger = logging.getLogger("app.payment_service")

# Estados em que vale perguntar de novo ao gateway. "expired" entra porque um Pix
# pode ser pago depois do vencimento.
REFRESHABLE = {PaymentStatus.PENDING, PaymentStatus.EXPIRED}


@dataclass(frozen=True, slots=True)
class PaymentResult:
    """Um pagamento e, se houver, os dados de Pix para o cliente pagar."""

    payment: Payment
    pix: PixQrCode | None = None


class PaymentService:
    def __init__(self, db: Session, gateway: PaymentGateway) -> None:
        self.db = db
        self.gateway = gateway

    def create_payment(self, data: PaymentCreate) -> PaymentResult:
        """Cria o pagamento: valor do catálogo, registro no banco e cobrança no gateway."""
        product = get_product(data.product_id)  # o valor vem do catálogo, nunca do cliente

        payment = Payment(
            id=uuid.uuid4(),
            product_id=product.id,
            description=product.name,
            amount=product.amount,
            currency="BRL",
            customer_name=data.customer_name,
            customer_email=data.customer_email,
            method=data.method,
            status=PaymentStatus.PENDING,
        )
        self.db.add(payment)
        self.db.commit()  # a tentativa fica registrada antes de falar com o gateway

        try:
            result = self.gateway.create_payment(
                GatewayPaymentRequest(
                    amount=payment.amount,
                    description=payment.description,
                    method=payment.method,
                    customer_name=payment.customer_name,
                    customer_email=payment.customer_email,
                    customer_cpf=data.customer_cpf,
                    external_reference=str(payment.id),
                )
            )
        except GatewayError:
            payment.status = PaymentStatus.FAILED
            self.db.commit()
            raise

        payment.gateway_payment_id = result.gateway_payment_id
        payment.status = result.status
        payment.gateway_raw_response = result.raw_response
        self.db.commit()
        return PaymentResult(payment, self._pix_for(payment))

    def get_payment(self, payment_id: uuid.UUID) -> PaymentResult:
        """Busca no banco; se ainda não estiver concluído, reconsulta o gateway."""
        payment = self.db.get(Payment, payment_id)
        if payment is None:
            raise PaymentNotFound()

        if payment.status in REFRESHABLE and payment.gateway_payment_id:
            self._refresh_from_gateway(payment)
        return PaymentResult(payment, self._pix_for(payment))

    def list_payments(self, page: int, page_size: int) -> tuple[list[Payment], int]:
        """Histórico, do mais recente para o mais antigo. Devolve (itens, total)."""
        total = self.db.scalar(select(func.count()).select_from(Payment)) or 0
        items = self.db.scalars(
            select(Payment)
            .order_by(Payment.created_at.desc(), Payment.id.desc())
            .limit(page_size)
            .offset((page - 1) * page_size)
        ).all()
        return list(items), total

    def _refresh_from_gateway(self, payment: Payment) -> None:
        """Atualiza o status. Se o gateway falhar, mantém o que já está salvo."""
        try:
            result = self.gateway.get_payment(payment.gateway_payment_id)
        except GatewayError as exc:
            logger.warning("Reconsulta falhou para %s: %s", payment.id, exc.detail)
            return
        if result.status != payment.status:
            payment.status = result.status
            payment.gateway_raw_response = result.raw_response
            self.db.commit()

    def _pix_for(self, payment: Payment) -> PixQrCode | None:
        """QR Code só para Pix aguardando pagamento. Falha aqui não derruba o pagamento."""
        if (
            payment.method != PaymentMethod.PIX
            or payment.status != PaymentStatus.PENDING
            or not payment.gateway_payment_id
        ):
            return None
        try:
            return self.gateway.get_pix_qr_code(payment.gateway_payment_id)
        except GatewayError as exc:
            logger.warning("QR Code indisponível para %s: %s", payment.id, exc.detail)
            return None