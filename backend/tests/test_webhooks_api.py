"""Testes da rota POST /webhooks/asaas."""
import uuid

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.core.config import get_settings
from app.core.database import Base, get_db
from app.main import app
from app.models.payment import Payment, PaymentMethod, PaymentStatus
from app.models.webhook_event import WebhookEvent

URL = "/webhooks/asaas"
EVENT = {
    "id": "evt_1",
    "event": "PAYMENT_RECEIVED",
    "payment": {"object": "payment", "id": "pay_1", "status": "RECEIVED"},
}


@pytest.fixture
def token() -> str:
    return get_settings().gateway_webhook_token.get_secret_value()


@pytest.fixture
def engine():
    engine = create_engine(
        "sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False}
    )
    Base.metadata.create_all(engine)
    return engine


@pytest.fixture
def client(engine):
    def override_db():
        with Session(engine, expire_on_commit=False) as session:
            yield session

    app.dependency_overrides[get_db] = override_db
    yield TestClient(app, raise_server_exceptions=False)
    app.dependency_overrides.clear()


@pytest.fixture
def payment_id(engine) -> uuid.UUID:
    pid = uuid.uuid4()  # guardado antes do commit: depois dele o objeto fica expirado/desanexado
    with Session(engine) as session:
        session.add(
            Payment(
                id=pid,
                product_id="hades",
                description="Hades",
                amount=5990,
                currency="BRL",
                customer_name="Ana Souza",
                customer_email="ana@example.com",
                method=PaymentMethod.PIX,
                status=PaymentStatus.PENDING,
                gateway_payment_id="pay_1",
            )
        )
        session.commit()
    return pid


def status_of(engine, payment_id) -> PaymentStatus:
    with Session(engine) as session:
        return session.get(Payment, payment_id).status


def test_valid_token_applies_event_without_login(client, engine, payment_id, token):
    response = client.post(URL, json=EVENT, headers={"asaas-access-token": token})

    assert response.status_code == 200
    assert response.json() == {"received": True}
    assert status_of(engine, payment_id) == PaymentStatus.APPROVED


@pytest.mark.parametrize("headers", [{}, {"asaas-access-token": "token-errado"}])
def test_missing_or_wrong_token_returns_401_and_changes_nothing(
    client, engine, payment_id, headers
):
    response = client.post(URL, json=EVENT, headers=headers)

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "invalid_webhook_token"
    assert status_of(engine, payment_id) == PaymentStatus.PENDING


def test_token_is_checked_before_the_body(client):
    response = client.post(URL, json={"qualquer": "coisa"}, headers={"asaas-access-token": "x"})
    assert response.status_code == 401


def test_without_configured_token_everything_is_refused(client, payment_id, monkeypatch):
    monkeypatch.setattr(get_settings(), "gateway_webhook_token", SecretStr(""))

    response = client.post(URL, json=EVENT, headers={"asaas-access-token": ""})

    assert response.status_code == 503
    assert response.json()["error"]["code"] == "webhook_not_configured"


def test_duplicate_delivery_returns_200_and_is_processed_once(client, engine, payment_id, token):
    headers = {"asaas-access-token": token}

    assert client.post(URL, json=EVENT, headers=headers).status_code == 200
    assert client.post(URL, json=EVENT, headers=headers).status_code == 200

    with Session(engine) as session:
        assert session.scalar(select(func.count()).select_from(WebhookEvent)) == 1


def test_invalid_payload_returns_400(client, token):
    response = client.post(URL, json={"event": "PAYMENT_RECEIVED"}, headers={"asaas-access-token": token})

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "invalid_webhook_payload"


def test_event_for_unknown_payment_still_returns_200(client, token):
    event = {**EVENT, "payment": {"id": "pay_desconhecida", "status": "RECEIVED"}}

    assert client.post(URL, json=event, headers={"asaas-access-token": token}).status_code == 200
