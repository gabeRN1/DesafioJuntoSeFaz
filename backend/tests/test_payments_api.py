"""Testes das rotas HTTP com gateway falso e SQLite em memória."""
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_gateway
from app.core.errors import GatewayError
from app.core.rate_limit import limiter
from app.gateways.base import GatewayPayment
from app.main import app
from app.models.payment import PaymentStatus
from tests.fakes import FakeGateway, seed_test_products

BODY = {
    "product_id": "hades",
    "customer_name": "Ana Souza",
    "customer_email": "ana@example.com",
    "customer_cpf": "123.456.789-09",
    "method": "pix",
}


@pytest.fixture
def gateway():
    return FakeGateway()


@pytest.fixture
def client(gateway, engine):
    with Session(engine, expire_on_commit=False) as session:
        seed_test_products(session)

    def override_db():
        with Session(engine, expire_on_commit=False) as session:
            yield session

    app.dependency_overrides[get_db] = override_db
    app.dependency_overrides[get_gateway] = lambda: gateway
    limiter.reset()  # cada teste começa com o contador zerado
    yield TestClient(app, raise_server_exceptions=False)
    app.dependency_overrides.clear()


def register_and_headers(client: TestClient, email: str = "ana@example.com") -> dict[str, str]:
    response = client.post(
        "/auth/register",
        json={"name": "Ana Souza", "email": email, "password": "senha-segura-1"},
    )
    assert response.status_code == 201
    token = response.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def auth_headers(client) -> dict[str, str]:
    return register_and_headers(client)


def idem(key: str = "chave-12345678") -> dict[str, str]:
    return {"Idempotency-Key": key}


# ---------- catálogo, saúde e proteção de rotas ----------


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_products_lists_only_active_games_from_the_database(client):
    response = client.get("/products")
    assert response.status_code == 200
    assert [p["id"] for p in response.json()] == ["celeste", "hades"]
    expected = {"id", "name", "description", "amount", "currency", "genre", "platform",
                "release_year", "cover_url"}
    assert expected <= response.json()[0].keys()


def test_get_single_product(client):
    response = client.get("/products/hades")
    assert response.status_code == 200
    assert response.json()["name"] == "Hades"
    assert response.json()["amount"] == 5990


@pytest.mark.parametrize("product_id", ["nao-existe", "jogo-inativo"])
def test_get_unknown_or_inactive_product_returns_404(client, product_id):
    response = client.get(f"/products/{product_id}")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "product_not_found"


def test_inactive_product_cannot_be_bought(client, gateway, auth_headers):
    response = client.post(
        "/payments", json={**BODY, "product_id": "jogo-inativo"}, headers=auth_headers
    )
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "product_not_found"
    assert gateway.create_calls == 0


def test_payments_routes_require_authentication(client):
    assert client.post("/payments", json=BODY).status_code == 401
    assert client.get("/payments").status_code == 401
    assert client.get("/payments/7d444840-9dc0-11d1-b245-5ffdce74fad2").status_code == 401


# ---------- POST /payments ----------


def test_create_payment_uses_catalog_price_and_returns_pix(client, gateway, auth_headers):
    response = client.post("/payments", json=BODY, headers=auth_headers)

    assert response.status_code == 201
    data = response.json()
    assert data["amount"] == 5990  # preço do servidor
    assert data["status"] == "pending"
    assert data["pix"]["copy_paste"] == "PIX-COPIA-E-COLA"
    assert "customer_cpf" not in data and "12345678909" not in response.text
    assert gateway.last_request.customer_cpf == "12345678909"  # CPF só vai ao gateway


def test_client_cannot_send_the_amount(client, gateway, auth_headers):
    response = client.post("/payments", json={**BODY, "amount": 1}, headers=auth_headers)

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"
    assert gateway.create_calls == 0


# ---------- método: "method" ou "billingType" ----------


def test_billing_type_pix_is_accepted_and_returns_the_qr_code(client, gateway, auth_headers):
    body = {key: value for key, value in BODY.items() if key != "method"}
    body["billingType"] = "PIX"

    response = client.post("/payments", json=body, headers=auth_headers)

    assert response.status_code == 201
    assert response.json()["method"] == "pix"
    assert response.json()["pix"]["copy_paste"] == "PIX-COPIA-E-COLA"
    assert gateway.last_request.method.value == "pix"


def test_billing_type_boleto_is_accepted(client, gateway, auth_headers):
    body = {key: value for key, value in BODY.items() if key != "method"}
    body["billingType"] = "BOLETO"

    response = client.post("/payments", json=body, headers=auth_headers)

    assert response.status_code == 201
    assert response.json()["method"] == "boleto"
    assert response.json()["pix"] is None  # boleto não tem QR Code


def test_method_and_billing_type_cannot_disagree(client, gateway, auth_headers):
    response = client.post("/payments", json={**BODY, "billingType": "BOLETO"}, headers=auth_headers)

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"
    assert gateway.create_calls == 0


def test_method_is_required(client, gateway, auth_headers):
    body = {key: value for key, value in BODY.items() if key != "method"}

    response = client.post("/payments", json=body, headers=auth_headers)

    assert response.status_code == 422
    assert gateway.create_calls == 0


def test_qr_code_failure_does_not_break_the_payment(client, gateway, auth_headers):
    """QR Code indisponível não derruba o pedido: ele continua valendo e o front repete."""
    gateway.qr_error = GatewayError(detail="QR Code ainda não gerado", upstream_status=404)

    response = client.post("/payments", json=BODY, headers=auth_headers)

    assert response.status_code == 201
    assert response.json()["status"] == "pending"
    assert response.json()["pix"] is None


def test_invalid_cpf_is_rejected(client, auth_headers):
    response = client.post(
        "/payments", json={**BODY, "customer_cpf": "111.111.111-11"}, headers=auth_headers
    )
    assert response.status_code == 422


def test_unknown_product_returns_404(client, gateway, auth_headers):
    response = client.post(
        "/payments", json={**BODY, "product_id": "nao-existe"}, headers=auth_headers
    )

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "product_not_found"
    assert gateway.create_calls == 0


def test_gateway_failure_returns_502_without_leaking_detail(client, gateway, auth_headers):
    gateway.create_error = GatewayError(detail="chave=SEGREDO timeout")

    response = client.post("/payments", json=BODY, headers=auth_headers)

    assert response.status_code == 502
    assert response.json()["error"]["code"] == "gateway_error"
    assert "SEGREDO" not in response.text


# ---------- idempotência ----------


def test_same_idempotency_key_returns_same_payment_and_charges_once(
    client, gateway, auth_headers
):
    headers = {**auth_headers, **idem()}
    first = client.post("/payments", json=BODY, headers=headers)
    second = client.post("/payments", json=BODY, headers=headers)

    assert first.status_code == second.status_code == 201
    assert first.json()["id"] == second.json()["id"]
    assert gateway.create_calls == 1


def test_different_users_can_use_same_idempotency_key(client, gateway, auth_headers):
    other_headers = register_and_headers(client, email="bruno@example.com")

    gateway.create_result = GatewayPayment("pay_1", PaymentStatus.PENDING, {})
    first = client.post("/payments", json=BODY, headers={**auth_headers, **idem()})

    gateway.create_result = GatewayPayment("pay_2", PaymentStatus.PENDING, {})
    second = client.post("/payments", json=BODY, headers={**other_headers, **idem()})

    assert first.status_code == second.status_code == 201
    assert first.json()["id"] != second.json()["id"]
    assert gateway.create_calls == 2


def test_same_key_with_different_product_returns_409(client, gateway, auth_headers):
    headers = {**auth_headers, **idem()}
    client.post("/payments", json=BODY, headers=headers)
    response = client.post(
        "/payments", json={**BODY, "product_id": "celeste"}, headers=headers
    )

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "idempotency_conflict"
    assert gateway.create_calls == 1


def test_malformed_idempotency_key_is_rejected(client, gateway, auth_headers):
    response = client.post(
        "/payments", json=BODY, headers={**auth_headers, **idem("curta")}
    )

    assert response.status_code == 422
    assert gateway.create_calls == 0


# ---------- GET /payments/{id} e histórico ----------


def test_get_payment_refreshes_pending_status(client, gateway, auth_headers):
    created = client.post("/payments", json=BODY, headers=auth_headers).json()
    gateway.get_result = GatewayPayment("pay_1", PaymentStatus.APPROVED, {"status": "RECEIVED"})

    response = client.get(f"/payments/{created['id']}", headers=auth_headers)

    assert response.status_code == 200
    assert response.json()["status"] == "approved"
    assert response.json()["pix"] is None  # pago: sem QR Code


def test_get_another_users_payment_returns_404(client, auth_headers):
    created = client.post("/payments", json=BODY, headers=auth_headers).json()
    other_headers = register_and_headers(client, email="bruno@example.com")

    response = client.get(f"/payments/{created['id']}", headers=other_headers)

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "payment_not_found"


def test_get_unknown_payment_returns_404(client, auth_headers):
    response = client.get(
        "/payments/7d444840-9dc0-11d1-b245-5ffdce74fad2", headers=auth_headers
    )

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "payment_not_found"


def test_get_payment_with_invalid_id_returns_422(client, auth_headers):
    assert client.get("/payments/nao-e-uuid", headers=auth_headers).status_code == 422


def test_history_is_paginated_and_isolated_by_user(client, gateway, auth_headers):
    for i in range(2):
        gateway.create_result = GatewayPayment(f"pay_{i}", PaymentStatus.PENDING, {})
        client.post("/payments", json=BODY, headers=auth_headers)

    other_headers = register_and_headers(client, email="bruno@example.com")
    gateway.create_result = GatewayPayment("pay_other", PaymentStatus.PENDING, {})
    client.post("/payments", json=BODY, headers=other_headers)

    page = client.get(
        "/payments", params={"page": 1, "page_size": 1}, headers=auth_headers
    ).json()

    assert page["total"] == 2
    assert len(page["items"]) == 1
    assert page["page"] == 1 and page["page_size"] == 1


def test_history_rejects_huge_page_size(client, auth_headers):
    assert (
        client.get("/payments", params={"page_size": 1000}, headers=auth_headers).status_code
        == 422
    )


# ---------- rate limit e CORS ----------


def test_rate_limit_returns_429_in_standard_format(client, auth_headers):
    # conftest: 3/minute. A mesma chave de idempotência evita criar 4 pagamentos.
    headers = {**auth_headers, **idem()}
    for _ in range(3):
        assert client.post("/payments", json=BODY, headers=headers).status_code == 201

    response = client.post("/payments", json=BODY, headers=headers)

    assert response.status_code == 429
    assert response.json()["error"]["code"] == "rate_limited"


def test_cors_preflight_allows_idempotency_key_from_front_origin(client):
    response = client.options(
        "/payments",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type,idempotency-key",
        },
    )

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"
    assert "idempotency-key" in response.headers["access-control-allow-headers"].lower()


def test_cors_blocks_other_origins(client):
    response = client.options(
        "/payments",
        headers={"Origin": "http://site-malicioso.com", "Access-Control-Request-Method": "POST"},
    )
    assert "access-control-allow-origin" not in response.headers