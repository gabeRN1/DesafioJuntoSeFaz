"""Testes do AsaasGateway com a API do Asaas simulada (respx): sem rede."""
import json

import httpx
import pytest
import respx

from app.core.errors import GatewayError
from app.gateways.asaas import PIX_QR_ATTEMPTS, AsaasGateway, map_status, to_reais
from app.gateways.base import GatewayPaymentRequest
from app.models.payment import PaymentMethod, PaymentStatus

BASE = "https://api-sandbox.asaas.com/v3"
CPF = "12345678909"


@pytest.fixture
def gateway():
    gw = AsaasGateway(base_url=BASE, api_key="chave-de-teste")
    yield gw
    gw.close()


@pytest.fixture
def payment_request():
    return GatewayPaymentRequest(
        amount=1990,
        description="E-book",
        method=PaymentMethod.PIX,
        customer_name="Ana",
        customer_email="ana@example.com",
        customer_cpf=CPF,
        external_reference="abc-123",
    )


@pytest.mark.parametrize(
    ("cents", "reais"), [(1990, 19.9), (1, 0.01), (100, 1.0), (3333, 33.33), (10, 0.1)]
)
def test_to_reais(cents, reais):
    assert to_reais(cents) == reais


@pytest.mark.parametrize(
    ("asaas_status", "expected"),
    [
        ("PENDING", PaymentStatus.PENDING),
        ("CONFIRMED", PaymentStatus.APPROVED),
        ("RECEIVED", PaymentStatus.APPROVED),
        ("OVERDUE", PaymentStatus.EXPIRED),
        ("REFUNDED", PaymentStatus.REFUNDED),
    ],
)
def test_map_status(asaas_status, expected):
    assert map_status(asaas_status) == expected


def test_unknown_status_is_never_approved():
    assert map_status("ALGO_NOVO") == PaymentStatus.PENDING


def test_create_payment_sends_customer_then_payment(gateway, payment_request):
    with respx.mock(base_url=BASE) as mock:
        customers = mock.post("/customers").mock(
            return_value=httpx.Response(200, json={"id": "cus_1", "cpfCnpj": CPF})
        )
        payments = mock.post("/payments").mock(
            return_value=httpx.Response(200, json={"id": "pay_1", "status": "PENDING", "value": 19.9})
        )
        result = gateway.create_payment(payment_request)

    assert result.gateway_payment_id == "pay_1"
    assert result.status == PaymentStatus.PENDING

    sent = json.loads(payments.calls.last.request.content)
    assert sent["customer"] == "cus_1"
    assert sent["billingType"] == "PIX"
    assert sent["value"] == 19.9  # 1990 centavos -> 19,90 reais
    assert sent["externalReference"] == "abc-123"
    assert customers.calls.last.request.headers["access_token"] == "chave-de-teste"


def test_cpf_is_sent_only_to_customers_and_never_stored(gateway, payment_request):
    with respx.mock(base_url=BASE) as mock:
        customers = mock.post("/customers").mock(
            return_value=httpx.Response(200, json={"id": "cus_1", "cpfCnpj": CPF})
        )
        payments = mock.post("/payments").mock(
            return_value=httpx.Response(200, json={"id": "pay_1", "status": "PENDING"})
        )
        result = gateway.create_payment(payment_request)

    assert json.loads(customers.calls.last.request.content)["cpfCnpj"] == CPF
    assert CPF not in payments.calls.last.request.content.decode()
    assert CPF not in json.dumps(result.raw_response)


def test_get_payment_maps_received_to_approved(gateway):
    with respx.mock(base_url=BASE) as mock:
        mock.get("/payments/pay_1").mock(
            return_value=httpx.Response(200, json={"id": "pay_1", "status": "RECEIVED"})
        )
        result = gateway.get_payment("pay_1")
    assert result.status == PaymentStatus.APPROVED


def test_api_error_becomes_gateway_error_without_leaking_detail(gateway, payment_request):
    body = {"errors": [{"code": "invalid_customer", "description": "CPF inválido"}]}
    with respx.mock(base_url=BASE) as mock:
        mock.post("/customers").mock(return_value=httpx.Response(400, json=body))
        with pytest.raises(GatewayError) as exc:
            gateway.create_payment(payment_request)
    assert "CPF inválido" in exc.value.detail  # vai para o log
    assert "CPF inválido" not in exc.value.message  # não vai para o cliente
    assert CPF not in exc.value.detail


@pytest.mark.parametrize(
    "response",
    [
        httpx.Response(401, json={"errors": [{"description": "chave inválida"}]}),
        httpx.Response(500, text="erro"),
        httpx.Response(200, text="isto não é json"),
        httpx.Response(200, json={"status": "PENDING"}),  # sem id
        httpx.Response(200, json=["lista"]),
    ],
)
def test_bad_responses_become_gateway_error(gateway, response):
    with respx.mock(base_url=BASE) as mock:
        mock.get("/payments/pay_1").mock(return_value=response)
        with pytest.raises(GatewayError):
            gateway.get_payment("pay_1")


def test_timeout_becomes_gateway_error(gateway):
    with respx.mock(base_url=BASE) as mock:
        mock.get("/payments/pay_1").mock(side_effect=httpx.ConnectTimeout("lento"))
        with pytest.raises(GatewayError) as exc:
            gateway.get_payment("pay_1")
    assert exc.value.status_code == 502

def test_get_pix_qr_code(gateway):
    body = {
        "encodedImage": "aGVsbG8=",
        "payload": "PAYLOAD-PIX-DE-TESTE",
        "expirationDate": "2026-12-01 23:59:59",
    }
    with respx.mock(base_url=BASE) as mock:
        route = mock.get("/payments/pay_1/pixQrCode").mock(
            return_value=httpx.Response(200, json=body)
        )
        qr = gateway.get_pix_qr_code("pay_1")

    assert qr.image_base64 == "aGVsbG8="
    assert qr.copy_paste == "PAYLOAD-PIX-DE-TESTE"
    assert qr.expiration_date == "2026-12-01 23:59:59"
    assert not route.calls.last.request.content  # GET com corpo vazio (senão o Asaas dá 403)


def test_qr_code_without_expiration_date_is_accepted(gateway):
    with respx.mock(base_url=BASE) as mock:
        mock.get("/payments/pay_1/pixQrCode").mock(
            return_value=httpx.Response(200, json={"encodedImage": "aGVsbG8=", "payload": "X"})
        )
        assert gateway.get_pix_qr_code("pay_1").expiration_date is None


@pytest.mark.parametrize("body", [{"payload": "X"}, {"encodedImage": "aGVsbG8="}])
def test_qr_code_missing_fields_becomes_gateway_error(gateway, body):
    with respx.mock(base_url=BASE) as mock:
        mock.get("/payments/pay_1/pixQrCode").mock(return_value=httpx.Response(200, json=body))
        with pytest.raises(GatewayError):
            gateway.get_pix_qr_code("pay_1")


def test_qr_code_api_error_becomes_gateway_error(gateway, monkeypatch):
    monkeypatch.setattr("app.gateways.asaas.PIX_QR_RETRY_DELAY", 0)
    with respx.mock(base_url=BASE) as mock:
        mock.get("/payments/pay_x/pixQrCode").mock(
            return_value=httpx.Response(404, json={"errors": [{"description": "não encontrada"}]})
        )
        with pytest.raises(GatewayError):
            gateway.get_pix_qr_code("pay_x")


def test_qr_code_not_ready_is_retried_until_it_exists(gateway, monkeypatch):
    """Logo após criar a cobrança o QR pode ainda não existir: o gateway tenta de novo."""
    monkeypatch.setattr("app.gateways.asaas.PIX_QR_RETRY_DELAY", 0)
    body = {"encodedImage": "aGVsbG8=", "payload": "PIX", "expirationDate": None}
    with respx.mock(base_url=BASE) as mock:
        route = mock.get("/payments/pay_1/pixQrCode").mock(
            side_effect=[
                httpx.Response(404, json={"errors": [{"description": "ainda não gerado"}]}),
                httpx.Response(200, json=body),
            ]
        )
        qr = gateway.get_pix_qr_code("pay_1")

    assert qr.copy_paste == "PIX"
    assert route.call_count == 2


def test_qr_code_gives_up_after_the_configured_attempts(gateway, monkeypatch):
    monkeypatch.setattr("app.gateways.asaas.PIX_QR_RETRY_DELAY", 0)
    with respx.mock(base_url=BASE) as mock:
        route = mock.get("/payments/pay_1/pixQrCode").mock(
            return_value=httpx.Response(404, json={"errors": [{"description": "ainda não"}]})
        )
        with pytest.raises(GatewayError):
            gateway.get_pix_qr_code("pay_1")

    assert route.call_count == PIX_QR_ATTEMPTS


def test_qr_code_refusal_is_not_retried(gateway, monkeypatch):
    """400 é recusa de configuração (conta sem chave Pix): repetir não resolve."""
    monkeypatch.setattr("app.gateways.asaas.PIX_QR_RETRY_DELAY", 0)
    with respx.mock(base_url=BASE) as mock:
        route = mock.get("/payments/pay_1/pixQrCode").mock(
            return_value=httpx.Response(400, json={"errors": [{"description": "sem chave Pix"}]})
        )
        with pytest.raises(GatewayError):
            gateway.get_pix_qr_code("pay_1")

    assert route.call_count == 1


def test_find_payment_by_reference_returns_mapped_payment(gateway):
    body = {"data": [{"id": "pay_7", "status": "RECEIVED", "externalReference": "abc-123"}]}
    with respx.mock(base_url=BASE) as mock:
        route = mock.get("/payments").mock(return_value=httpx.Response(200, json=body))
        result = gateway.find_payment_by_reference("abc-123")

    assert result.gateway_payment_id == "pay_7"
    assert result.status == PaymentStatus.APPROVED
    assert route.calls.last.request.url.params["externalReference"] == "abc-123"
    assert not route.calls.last.request.content  # GET com corpo vazio


def test_find_payment_by_reference_returns_none_when_not_found(gateway):
    with respx.mock(base_url=BASE) as mock:
        mock.get("/payments").mock(return_value=httpx.Response(200, json={"data": []}))
        assert gateway.find_payment_by_reference("abc-123") is None


def test_find_payment_by_reference_bad_body_becomes_gateway_error(gateway):
    with respx.mock(base_url=BASE) as mock:
        mock.get("/payments").mock(return_value=httpx.Response(200, json={"foo": "bar"}))
        with pytest.raises(GatewayError):
            gateway.find_payment_by_reference("abc-123")
