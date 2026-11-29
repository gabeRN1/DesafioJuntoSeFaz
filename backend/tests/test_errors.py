"""Testes do formato padronizado de erros."""
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.errors import GatewayError, PaymentNotFound, register_error_handlers
from app.schemas.payment import PaymentCreate

app = FastAPI()
register_error_handlers(app)


@app.get("/payment-missing")
def payment_missing():
    raise PaymentNotFound()


@app.get("/gateway-down")
def gateway_down():
    raise GatewayError(detail="timeout falando com api.exemplo.com, chave=SEGREDO")


@app.get("/bug")
def bug():
    raise RuntimeError("detalhe interno com SEGREDO")


@app.post("/echo")
def echo(body: PaymentCreate):
    return {"ok": True}


@pytest.fixture
def client():
    # raise_server_exceptions=False: o teste enxerga a resposta 500 que o cliente veria
    return TestClient(app, raise_server_exceptions=False)


def test_domain_error_uses_standard_format(client):
    response = client.get("/payment-missing")
    assert response.status_code == 404
    assert response.json() == {
        "error": {"code": "payment_not_found", "message": "Pagamento não encontrado."}
    }


def test_gateway_error_does_not_leak_internal_detail(client):
    response = client.get("/gateway-down")
    assert response.status_code == 502
    assert response.json()["error"]["code"] == "gateway_error"
    assert "SEGREDO" not in response.text


def test_unexpected_error_returns_generic_500(client):
    response = client.get("/bug")
    assert response.status_code == 500
    assert response.json()["error"]["code"] == "internal_error"
    assert "SEGREDO" not in response.text
    assert "Traceback" not in response.text


def test_validation_error_lists_fields_without_echoing_input(client):
    payload = {
        "product_id": "ebook",
        "customer_name": "Ana",
        "customer_email": "ana@example.com",
        "customer_cpf": "12345678900",
        "method": "pix",
    }
    response = client.post("/echo", json=payload)
    body = response.json()["error"]
    assert response.status_code == 422
    assert body["code"] == "validation_error"
    assert body["fields"] == [{"field": "customer_cpf", "message": "CPF inválido"}]
    assert "12345678900" not in response.text


def test_unknown_route_uses_standard_format(client):
    response = client.get("/nao-existe")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"