"""Gateway Asaas: a única parte do sistema que conhece a API do Asaas."""
import logging
import time
from datetime import date, timedelta
from typing import Any
from urllib.parse import quote

import httpx

from app.core.errors import GatewayError
from app.gateways.base import GatewayPayment, GatewayPaymentRequest, PaymentGateway, PixQrCode
from app.models.payment import PaymentMethod, PaymentStatus

logger = logging.getLogger("app.gateways.asaas")

# Único lugar com a tradução status do Asaas -> status interno.
# CONFIRMED = pago, saldo ainda não liberado; RECEIVED = saldo disponível.
# RECEIVED_IN_CASH = baixa manual (receiveInCash): o gateway não processou o dinheiro.
STATUS_MAP: dict[str, PaymentStatus] = {
    "PENDING": PaymentStatus.PENDING,
    "CONFIRMED": PaymentStatus.APPROVED,
    "RECEIVED": PaymentStatus.APPROVED,
    "RECEIVED_IN_CASH": PaymentStatus.APPROVED,
    "OVERDUE": PaymentStatus.EXPIRED,
    "REFUNDED": PaymentStatus.REFUNDED,
}

BILLING_TYPES = {PaymentMethod.PIX: "PIX", PaymentMethod.BOLETO: "BOLETO"}
DUE_DAYS = {PaymentMethod.PIX: 1, PaymentMethod.BOLETO: 3}

# O QR Code do Pix pode demorar alguns instantes para existir logo após a cobrança ser
# criada. Retry curto e limitado: o front precisa do QR junto com a resposta do checkout.
PIX_QR_ATTEMPTS = 3
PIX_QR_RETRY_DELAY = 0.7  # segundos


def _is_pix_qr_retryable(error: GatewayError) -> bool:
    """Vale repetir a busca do QR Code?

    404 = ainda não está pronto; 5xx ou erro de rede = falha do gateway, vale tentar de
    novo. 400 é recusa de configuração (conta sem chave Pix): repetir não resolve.
    """
    status = error.upstream_status
    if status is None:
        return True  # timeout/DNS: pode ser momentâneo
    return status == 404 or status >= 500


def map_status(asaas_status: str) -> PaymentStatus:
    """Traduz o status do Asaas. Desconhecido vira 'pending': nunca aprova sem certeza."""
    status = STATUS_MAP.get(asaas_status)
    if status is None:
        logger.warning("Status desconhecido do Asaas: %s (tratado como pending)", asaas_status)
        return PaymentStatus.PENDING
    return status


def to_reais(cents: int) -> float:
    """Converte centavos (nosso padrão) para reais (o que o Asaas espera)."""
    return round(cents / 100, 2)


def _error_descriptions(response: httpx.Response) -> str:
    """Extrai as mensagens do corpo de erro do Asaas ({"errors": [{"description": ...}]})."""
    try:
        errors = response.json().get("errors", [])
        return "; ".join(str(error.get("description", "")) for error in errors) or "sem detalhes"
    except (ValueError, AttributeError):
        return "sem detalhes"


class AsaasGateway(PaymentGateway):
    """Implementação do PaymentGateway para a API v3 do Asaas."""

    def __init__(self, base_url: str, api_key: str, timeout: float = 15.0) -> None:
        self._client = httpx.Client(
            base_url=base_url,
            timeout=timeout,
            headers={
                "Content-Type": "application/json",
                "User-Agent": "loja-digital-desafio",
                "access_token": api_key,
            },
        )

    def close(self) -> None:
        self._client.close()

    def create_payment(self, request: GatewayPaymentRequest) -> GatewayPayment:
        # Passo 1: o Asaas exige um cliente. O CPF vai só nesta chamada e a resposta
        # (que contém o CPF) não é guardada.
        customer = self._request(
            "POST",
            "/customers",
            json={
                "name": request.customer_name,
                "cpfCnpj": request.customer_cpf,
                "email": request.customer_email,
            },
        )
        customer_id = customer.get("id")
        if not customer_id:
            raise GatewayError(detail="cliente criado sem id")

        # Passo 2: a cobrança, ligada ao cliente. O valor vai em reais.
        data = self._request(
            "POST",
            "/payments",
            json={
                "customer": customer_id,
                "billingType": BILLING_TYPES[request.method],
                "value": to_reais(request.amount),
                "dueDate": (date.today() + timedelta(days=DUE_DAYS[request.method])).isoformat(),
                "description": request.description,
                "externalReference": request.external_reference,
            },
        )
        return self._to_gateway_payment(data)

    def get_payment(self, gateway_payment_id: str) -> GatewayPayment:
        data = self._request("GET", f"/payments/{quote(gateway_payment_id, safe='')}")
        return self._to_gateway_payment(data)

    def find_payment_by_reference(self, external_reference: str) -> GatewayPayment | None:
        """Lista cobranças filtrando por externalReference (o id do nosso pagamento)."""
        data = self._request(
            "GET", "/payments", params={"externalReference": external_reference, "limit": 1}
        )
        items = data.get("data")
        if not isinstance(items, list):
            raise GatewayError(detail="listagem de cobranças sem o campo data")
        if not items:
            return None
        return self._to_gateway_payment(items[0])

    def get_pix_qr_code(self, gateway_payment_id: str) -> PixQrCode:
        """Busca o QR Code do Pix (imagem base64 + código copia-e-cola).

        Logo depois de criar a cobrança, o QR pode ainda não estar pronto: nesse caso o
        Asaas responde 404. Aqui há retry curto, porque o front precisa do QR na mesma
        resposta do checkout. Recusa de configuração (400, por exemplo conta sem chave
        Pix) não é retentada: repetir não resolve.
        """
        path = f"/payments/{quote(gateway_payment_id, safe='')}/pixQrCode"
        last_error: GatewayError | None = None

        for attempt in range(1, PIX_QR_ATTEMPTS + 1):
            try:
                data = self._request("GET", path)
            except GatewayError as exc:
                last_error = exc
                if not _is_pix_qr_retryable(exc) or attempt == PIX_QR_ATTEMPTS:
                    raise
                logger.info(
                    "QR Code do Pix ainda não pronto (tentativa %d/%d): %s",
                    attempt,
                    PIX_QR_ATTEMPTS,
                    exc.detail,
                )
                time.sleep(PIX_QR_RETRY_DELAY)
                continue

            try:
                return PixQrCode(
                    image_base64=data["encodedImage"],
                    copy_paste=data["payload"],
                    expiration_date=data.get("expirationDate"),
                )
            except KeyError as exc:
                raise GatewayError(detail=f"QR Code sem o campo {exc}") from exc

        raise last_error or GatewayError(detail="QR Code do Pix indisponível")

    def receive_payment(
        self, gateway_payment_id: str, amount_cents: int, payment_date: date
    ) -> GatewayPayment:
        """Baixa manual (receiveInCash). O Asaas dispara o evento PAYMENT_RECEIVED.

        O Asaas recusa data de pagamento futura. O relógio do sandbox às vezes anda um dia
        atrás do nosso, então, se recusar por causa da data, tentamos o dia anterior.
        """
        path = f"/payments/{quote(gateway_payment_id, safe='')}/receiveInCash"
        body = {
            "paymentDate": payment_date.isoformat(),
            "value": to_reais(amount_cents),
            "notifyCustomer": False,
        }
        try:
            data = self._request("POST", path, json=body)
        except GatewayError:
            body["paymentDate"] = (payment_date - timedelta(days=1)).isoformat()
            data = self._request("POST", path, json=body)
        return self._to_gateway_payment(data)

    def cancel_payment(self, gateway_payment_id: str) -> GatewayPayment:
        """Remove a cobrança no Asaas (o evento PAYMENT_DELETED cancela do nosso lado)."""
        data = self._request("DELETE", f"/payments/{quote(gateway_payment_id, safe='')}")
        return GatewayPayment(
            gateway_payment_id=gateway_payment_id,
            status=PaymentStatus.CANCELED,
            raw_response=data,
        )

    def refund_payment(self, gateway_payment_id: str, amount_cents: int) -> GatewayPayment:
        """Estorna o valor recebido (total ou parcial)."""
        data = self._request(
            "POST",
            f"/payments/{quote(gateway_payment_id, safe='')}/refund",
            json={"value": to_reais(amount_cents)},
        )
        return self._to_gateway_payment(data)

    def _request(self, method: str, path: str, **kwargs: Any) -> dict[str, Any]:
        """Faz a chamada e traduz qualquer falha em GatewayError (sem vazar segredos)."""
        try:
            response = self._client.request(method, path, **kwargs)
        except httpx.HTTPError as exc:  # timeout, DNS, conexão recusada...
            raise GatewayError(detail=f"{method} {path}: {type(exc).__name__}") from exc

        if response.is_error:
            detail = f"{method} {path} -> {response.status_code}: {_error_descriptions(response)}"
            raise GatewayError(detail=detail, upstream_status=response.status_code)

        try:
            data = response.json()
        except ValueError as exc:
            raise GatewayError(detail=f"{method} {path}: resposta não é JSON") from exc
        if not isinstance(data, dict):
            raise GatewayError(detail=f"{method} {path}: resposta inesperada")
        return data

    @staticmethod
    def _to_gateway_payment(data: dict[str, Any]) -> GatewayPayment:
        try:
            return GatewayPayment(
                gateway_payment_id=data["id"],
                status=map_status(data["status"]),
                raw_response=data,
            )
        except KeyError as exc:
            raise GatewayError(detail=f"resposta do pagamento sem o campo {exc}") from exc