"""Testes das ações de operação: quem pode, o que acontece e o que o gateway recebe."""
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_gateway
from app.core.errors import GatewayError
from app.core.rate_limit import limiter
from app.gateways.base import GatewayPayment
from app.main import app
from app.models.payment import PaymentStatus
from app.models.user import User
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
    limiter.reset()
    yield TestClient(app, raise_server_exceptions=False)
    app.dependency_overrides.clear()


def register(client: TestClient, email: str) -> dict[str, str]:
    response = client.post(
        "/auth/register",
        json={"name": "Ana Souza", "email": email, "password": "senha-segura-1"},
    )
    assert response.status_code == 201
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def promote(session: Session, email: str) -> None:
    """Promove a conta no banco do servidor (o que o script create_admin.py faz)."""
    user = session.scalar(select(User).where(User.email == email))
    user.is_admin = True
    session.commit()


@pytest.fixture
def customer_headers(client):
    return register(client, "ana@example.com")


@pytest.fixture
def admin_headers(client, db_session):
    headers = register(client, "op@example.com")
    promote(db_session, "op@example.com")
    return headers


def create_payment(
    client: TestClient, headers: dict[str, str], gateway: FakeGateway, gateway_id: str = "pay_1"
) -> dict:
    """Cria um pagamento. Cada pagamento precisa de um id de gateway só seu."""
    gateway.create_result = GatewayPayment(gateway_id, PaymentStatus.PENDING, {})
    response = client.post("/payments", json=BODY, headers=headers)
    assert response.status_code == 201
    return response.json()


# ---------- a conta vem do servidor ----------


def test_me_returns_the_account_from_the_server(client, customer_headers):
    response = client.get("/auth/me", headers=customer_headers)

    assert response.status_code == 200
    assert response.json()["email"] == "ana@example.com"
    assert response.json()["is_admin"] is False


def test_me_reports_admin_accounts(client, admin_headers):
    response = client.get("/auth/me", headers=admin_headers)

    assert response.status_code == 200
    assert response.json()["is_admin"] is True


# ---------- permissão ----------


@pytest.mark.parametrize("action", ["approve", "cancel", "refund"])
def test_customer_cannot_use_admin_actions(client, gateway, customer_headers, action):
    payment = create_payment(client, customer_headers, gateway)

    response = client.post(f"/payments/{payment['id']}/{action}", headers=customer_headers)

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "forbidden"
    assert gateway.receive_calls == [] and gateway.cancel_calls == [] and gateway.refund_calls == []


def test_customer_cannot_list_all_payments(client, customer_headers):
    response = client.get("/admin/payments", headers=customer_headers)

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "forbidden"


def test_admin_actions_require_authentication(client):
    payment_id = "7d444840-9dc0-11d1-b245-5ffdce74fad2"

    assert client.post(f"/payments/{payment_id}/approve").status_code == 401
    assert client.get("/admin/payments").status_code == 401


# ---------- ações de operação ----------


def test_approve_asks_the_gateway_to_settle_the_charge(client, gateway, admin_headers):
    payment = create_payment(client, admin_headers, gateway)

    response = client.post(f"/payments/{payment['id']}/approve", headers=admin_headers)

    assert response.status_code == 200
    assert response.json()["status"] == "approved"
    gateway_id, amount, _payment_date = gateway.receive_calls[0]
    assert gateway_id == "pay_1"
    assert amount == 5990  # valor do catálogo


def test_approve_uses_the_payment_date(client, gateway, admin_headers):
    payment = create_payment(client, admin_headers, gateway)

    client.post(f"/payments/{payment['id']}/approve", headers=admin_headers)

    _gateway_id, _amount, payment_date = gateway.receive_calls[0]
    assert payment_date.year >= 2026


def test_cancel_removes_the_charge_at_the_gateway(client, gateway, admin_headers):
    payment = create_payment(client, admin_headers, gateway)

    response = client.post(f"/payments/{payment['id']}/cancel", headers=admin_headers)

    assert response.status_code == 200
    assert response.json()["status"] == "canceled"
    assert gateway.cancel_calls == ["pay_1"]


def test_refund_returns_the_money(client, gateway, admin_headers):
    payment = create_payment(client, admin_headers, gateway)

    response = client.post(f"/payments/{payment['id']}/refund", headers=admin_headers)

    assert response.status_code == 200
    assert response.json()["status"] == "refunded"
    assert gateway.refund_calls == [("pay_1", 5990)]


def test_refund_that_the_gateway_refuses_becomes_a_clear_error(
    client, gateway, admin_headers
):
    payment = create_payment(client, admin_headers, gateway)
    gateway.refund_error = GatewayError(
        detail="POST /payments/pay_1/refund -> 400: Somente é possível estornar cobranças "
        "recebidas ou confirmadas."
    )

    response = client.post(f"/payments/{payment['id']}/refund", headers=admin_headers)

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "refund_not_allowed"


def test_other_gateway_failures_stay_as_gateway_error(client, gateway, admin_headers):
    payment = create_payment(client, admin_headers, gateway)
    gateway.refund_error = GatewayError(detail="timeout")

    response = client.post(f"/payments/{payment['id']}/refund", headers=admin_headers)

    assert response.status_code == 502
    assert response.json()["error"]["code"] == "gateway_error"


def test_admin_list_shows_payments_of_every_customer(
    client, gateway, admin_headers, customer_headers
):
    create_payment(client, customer_headers, gateway, "pay_cli")
    gateway.create_result = GatewayPayment("pay_op", PaymentStatus.PENDING, {})
    client.post("/payments", json={**BODY, "customer_email": "op@example.com"}, headers=admin_headers)

    response = client.get("/admin/payments", headers=admin_headers)

    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 2
    assert {item["customer_email"] for item in data["items"]} == {
        "ana@example.com",
        "op@example.com",
    }


def test_admin_list_is_paginated(client, gateway, admin_headers):
    for i in range(3):
        create_payment(client, admin_headers, gateway, f"pay_{i}")

    response = client.get(
        "/admin/payments", params={"page": 1, "page_size": 2}, headers=admin_headers
    )

    assert response.json()["total"] == 3
    assert len(response.json()["items"]) == 2


def test_action_on_unknown_payment_returns_404(client, admin_headers):
    response = client.post(
        "/payments/7d444840-9dc0-11d1-b245-5ffdce74fad2/approve", headers=admin_headers
    )

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "payment_not_found"
