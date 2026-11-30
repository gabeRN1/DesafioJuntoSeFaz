"""Regra de negócio dos pagamentos: orquestra catálogo, banco e gateway."""
import logging
import uuid
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import GatewayError, IdempotencyConflict, PaymentNotFound, RefundNotAllowed
from app.gateways.base import GatewayPaymentRequest, PaymentGateway, PixQrCode
from app.models.payment import Payment, PaymentMethod, PaymentStatus
from app.schemas.payment import PaymentCreate
from app.services.catalog import CatalogService

logger = logging.getLogger("app.payment_service")

# Estados em que vale perguntar de novo ao gateway. "expired" entra porque um Pix
# pode ser pago depois do vencimento.
REFRESHABLE = {PaymentStatus.PENDING, PaymentStatus.EXPIRED}

# Um pagamento "pending" sem id de gateway só é considerado órfão depois deste tempo.
# Antes disso a requisição que o criou ainda pode estar falando com o gateway
# (2 chamadas de até 15s cada), e mexer nele causaria uma corrida.
ORPHAN_GRACE = timedelta(minutes=2)


@dataclass(frozen=True, slots=True)
class PaymentResult:
    """Um pagamento e, se houver, os dados de Pix para o cliente pagar."""

    payment: Payment
    pix: PixQrCode | None = None


class PaymentService:
    def __init__(
        self, db: Session, gateway: PaymentGateway, orphan_grace: timedelta = ORPHAN_GRACE
    ) -> None:
        self.db = db
        self.gateway = gateway
        self.catalog = CatalogService(db)
        self.orphan_grace = orphan_grace

    def create_payment(
        self,
        data: PaymentCreate,
        user_id: uuid.UUID,
        idempotency_key: str | None = None,
    ) -> PaymentResult:
        """Cria o pagamento: valor do catálogo, registro no banco e cobrança no gateway.

        Com idempotency_key, repetir a chamada devolve o pagamento já criado em vez de
        cobrar de novo (cliques duplos, retry de rede). O escopo da chave é por usuário.
        """
        product = self.catalog.get_product(data.product_id)  # valor do catálogo, nunca do cliente

        if idempotency_key:
            existing = self._find_by_key(user_id, idempotency_key)
            if existing is not None:
                return self._replay(existing, data, user_id)

        payment = Payment(
            id=uuid.uuid4(),
            user_id=user_id,
            product_id=product.id,
            description=product.name,
            amount=product.amount,
            currency="BRL",
            customer_name=data.customer_name,
            customer_email=data.customer_email,
            method=data.payment_method,
            status=PaymentStatus.PENDING,
            idempotency_key=idempotency_key,
        )
        self.db.add(payment)
        try:
            self.db.commit()  # a tentativa fica registrada antes de falar com o gateway
        except IntegrityError:
            # Duas requisições com a mesma chave chegaram juntas: o UNIQUE barrou a segunda.
            self.db.rollback()
            existing = self._find_by_key(user_id, idempotency_key) if idempotency_key else None
            if existing is None:
                raise  # violação de outra natureza: não é daqui que se resolve
            return self._replay(existing, data, user_id)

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

    def get_payment(self, payment_id: uuid.UUID, user_id: uuid.UUID) -> PaymentResult:
        """Busca no banco (apenas do dono); se ainda não estiver concluído, reconsulta o gateway."""
        payment = self.db.scalar(
            select(Payment).where(Payment.id == payment_id, Payment.user_id == user_id)
        )
        if payment is None:
            raise PaymentNotFound()

        if payment.gateway_payment_id:
            if payment.status in REFRESHABLE:
                self._refresh_from_gateway(payment)
        elif payment.status == PaymentStatus.PENDING:
            self._recover_orphan(payment)  # pending sem id de gateway: processo caiu no meio
        return PaymentResult(payment, self._pix_for(payment))

    def list_payments(
        self, user_id: uuid.UUID, page: int, page_size: int
    ) -> tuple[list[Payment], int]:
        """Histórico do usuário, do mais recente para o mais antigo. Devolve (itens, total)."""
        total = (
            self.db.scalar(
                select(func.count()).select_from(Payment).where(Payment.user_id == user_id)
            )
            or 0
        )
        items = self.db.scalars(
            select(Payment)
            .where(Payment.user_id == user_id)
            .order_by(Payment.created_at.desc(), Payment.id.desc())
            .limit(page_size)
            .offset((page - 1) * page_size)
        ).all()
        return list(items), total

    def list_all_payments(self, page: int, page_size: int) -> tuple[list[Payment], int]:
        """Histórico de todos os clientes. Só a administração usa (para conferir cobranças)."""
        total = self.db.scalar(select(func.count()).select_from(Payment)) or 0
        items = self.db.scalars(
            select(Payment)
            .order_by(Payment.created_at.desc(), Payment.id.desc())
            .limit(page_size)
            .offset((page - 1) * page_size)
        ).all()
        return list(items), total

    def approve_payment(self, payment_id: uuid.UUID) -> PaymentResult:
        """Baixa manual: o gateway marca a cobrança como recebida.

        O status local é atualizado na hora e o webhook do gateway confirma depois
        (os dois caminhos convergem para o mesmo estado).
        """
        payment = self._require_gateway_payment(payment_id)
        result = self.gateway.receive_payment(
            payment.gateway_payment_id, payment.amount, self._payment_date(payment)
        )
        payment.status = result.status
        payment.gateway_raw_response = result.raw_response
        self.db.commit()
        return PaymentResult(payment, self._pix_for(payment))

    def cancel_payment(self, payment_id: uuid.UUID) -> PaymentResult:
        """Cancela a cobrança no gateway."""
        payment = self._require_gateway_payment(payment_id)
        result = self.gateway.cancel_payment(payment.gateway_payment_id)
        payment.status = result.status
        payment.gateway_raw_response = result.raw_response
        self.db.commit()
        return PaymentResult(payment, self._pix_for(payment))

    def refund_payment(self, payment_id: uuid.UUID) -> PaymentResult:
        """Estorna o valor recebido."""
        payment = self._require_gateway_payment(payment_id)
        try:
            result = self.gateway.refund_payment(payment.gateway_payment_id, payment.amount)
        except GatewayError as exc:
            # O Asaas só estorna cobrança que ele mesmo processou (Pix/cartão recebidos).
            # Baixa manual não volta atrás por lá: o erro do gateway é traduzido aqui.
            if "estornar" in (exc.detail or "").lower():
                raise RefundNotAllowed() from None
            raise
        payment.status = result.status
        payment.gateway_raw_response = result.raw_response
        self.db.commit()
        return PaymentResult(payment, self._pix_for(payment))

    def _require_gateway_payment(self, payment_id: uuid.UUID) -> Payment:
        """Acha o pagamento para uma ação de operação. Sem id do gateway, não há o que fazer."""
        payment = self.db.get(Payment, payment_id)
        if payment is None:
            raise PaymentNotFound()
        if not payment.gateway_payment_id:
            raise GatewayError(detail="pagamento sem id do gateway: nada a operar no Asaas")
        return payment

    @staticmethod
    def _payment_date(payment: Payment) -> date:
        """Dia da compra: é a data que a baixa manual usa."""
        created = payment.created_at
        if created.tzinfo is None:  # SQLite devolve datas sem fuso; guardamos tudo em UTC
            created = created.replace(tzinfo=timezone.utc)
        return created.date()

    def reconcile_orphans(self) -> int:
        """Resolve todos os pagamentos órfãos antigos. Devolve quantos foram resolvidos.

        Pensado para rodar por script/cron (scripts/reconcile_payments.py).
        """
        orphans = self.db.scalars(
            select(Payment).where(
                Payment.status == PaymentStatus.PENDING, Payment.gateway_payment_id.is_(None)
            )
        ).all()
        return sum(1 for payment in orphans if self._recover_orphan(payment))

    def _find_by_key(self, user_id: uuid.UUID, idempotency_key: str) -> Payment | None:
        return self.db.scalar(
            select(Payment).where(
                Payment.user_id == user_id, Payment.idempotency_key == idempotency_key
            )
        )

    def _replay(
        self, existing: Payment, data: PaymentCreate, user_id: uuid.UUID
    ) -> PaymentResult:
        """Mesma chave, mesmo pedido: devolve o que já existe. Pedido diferente: 409."""
        same_request = (
            existing.product_id == data.product_id
            and existing.method == data.payment_method
            and existing.customer_email == data.customer_email
        )
        if not same_request:
            raise IdempotencyConflict()
        return self.get_payment(existing.id, user_id)

    def _recover_orphan(self, payment: Payment) -> bool:
        """Pergunta ao gateway pelo nosso id. Achou: adota; não achou: marca como failed.

        Devolve True se o pagamento foi resolvido. Se for novo demais ou o gateway
        estiver fora do ar, não mexe em nada (tenta de novo na próxima consulta).
        """
        created = payment.created_at
        if created.tzinfo is None:  # SQLite devolve datas sem fuso; guardamos tudo em UTC
            created = created.replace(tzinfo=timezone.utc)
        if datetime.now(timezone.utc) - created < self.orphan_grace:
            return False

        try:
            found = self.gateway.find_payment_by_reference(str(payment.id))
        except GatewayError as exc:
            logger.warning("Recuperação falhou para %s: %s", payment.id, exc.detail)
            return False

        if found is None:  # o gateway nunca recebeu a cobrança
            payment.status = PaymentStatus.FAILED
        else:
            payment.gateway_payment_id = found.gateway_payment_id
            payment.status = found.status
            payment.gateway_raw_response = found.raw_response
        self.db.commit()
        return True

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