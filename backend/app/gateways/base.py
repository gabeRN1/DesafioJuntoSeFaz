"""Contrato que todo gateway de pagamento precisa cumprir.

O service só conhece esta interface. Os detalhes do gateway (URLs, headers,
nomes de campos, status) ficam dentro de cada implementação.
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import date
from typing import Any

from app.models.payment import PaymentMethod, PaymentStatus


@dataclass(frozen=True, slots=True)
class GatewayPaymentRequest:
    """O que o service pede ao gateway para criar um pagamento. Valor em centavos."""

    amount: int
    description: str
    method: PaymentMethod
    customer_name: str
    customer_email: str
    customer_cpf: str = field(repr=False)  # só passa por aqui; nunca é salvo nem logado
    external_reference: str  # id do nosso pagamento, para cruzar os registros


@dataclass(frozen=True, slots=True)
class GatewayPayment:
    """O que o gateway devolve, já traduzido para o vocabulário interno."""

    gateway_payment_id: str
    status: PaymentStatus  # já mapeado: quem chama nunca vê o status do gateway
    raw_response: dict[str, Any]  # guardado para auditoria (sem segredos nem CPF)


@dataclass(frozen=True, slots=True)
class PixQrCode:
    """Dados para o cliente pagar um Pix."""

    image_base64: str  # imagem do QR Code em Base64
    copy_paste: str  # código "Pix Copia e Cola"
    expiration_date: str | None  # como o gateway informa; None se não vier


class PaymentGateway(ABC):
    """Interface de um gateway. Implementações lançam GatewayError em caso de falha."""

    @abstractmethod
    def create_payment(self, request: GatewayPaymentRequest) -> GatewayPayment:
        """Cria o pagamento no gateway e devolve o id e o status inicial."""

    @abstractmethod
    def get_payment(self, gateway_payment_id: str) -> GatewayPayment:
        """Consulta o pagamento no gateway e devolve o status atual."""

    @abstractmethod
    def get_pix_qr_code(self, gateway_payment_id: str) -> PixQrCode:
        """Busca o QR Code e o Pix Copia e Cola de um pagamento (nada disso é salvo)."""

    @abstractmethod
    def find_payment_by_reference(self, external_reference: str) -> GatewayPayment | None:
        """Procura pelo nosso id (external_reference). None se o gateway não conhece."""

    @abstractmethod
    def receive_payment(
        self, gateway_payment_id: str, amount_cents: int, payment_date: date
    ) -> GatewayPayment:
        """Baixa manual da cobrança (o dinheiro entrou fora do processamento do gateway).

        É a operação de operação: serve para o sandbox e para casos em que o gateway não
        recebeu a confirmação. O gateway deve avisar o resto do sistema (webhook).
        """

    @abstractmethod
    def cancel_payment(self, gateway_payment_id: str) -> GatewayPayment:
        """Cancela/remove a cobrança no gateway."""

    @abstractmethod
    def refund_payment(self, gateway_payment_id: str, amount_cents: int) -> GatewayPayment:
        """Estorna (no todo ou em parte) o valor já recebido."""
