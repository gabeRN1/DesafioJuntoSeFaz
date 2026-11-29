"""Testes do WebhookService com SQLite em memória."""
import uuid

import pytest
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.core.database import Base
from app.models.payment import Payment, PaymentMethod, PaymentStatus
from app.models.webhook_event import WebhookEvent
from app.schemas.webhooks import AsaasWebhookPayload
from app.services.webhook_service import WebhookService


@pytest.fixture
def db():
    engine = create_engine("sqlite://", poolclass=StaticPool)
    Base.metadata.create_all(engine)
    with Session(engine, expire_on_commit=False) as session:
        yield session


@pytest.fixture
def service(db):
    return WebhookService(db)


def make_payment(db, status=PaymentStatus.PENDING, gateway_id: str | None = "pay_1") -> Payment:
    payment = Payment(
        id=uuid.uuid4(),
        product_id="curso-fastapi",
        description="Curso: APIs com FastAPI",
        amount=4990,
        currency="BRL",
        customer_name="Ana Souza",
        customer_email="ana@example.com",
        method=PaymentMethod.PIX,
        status=status,
        gateway_payment_id=gateway_id,
    )
    db.add(payment)
    db.commit()
    return payment


def event(event_id="evt_1", event_type="PAYMENT_RECEIVED", status="RECEIVED", pay_id="pay_1", ref=None):
    payment = {"object": "payment", "id": pay_id}
    if status is not None:
        payment["status"] = status
    if ref is not None:
        payment["externalReference"] = ref
    raw = {"id": event_id, "event": event_type, "payment": payment}
    return AsaasWebhookPayload.model_validate(raw), raw


def count_events(db) -> int:
    return db.scalar(select(func.count()).select_from(WebhookEvent))


def test_payment_received_approves_the_payment(service, db):
    payment = make_payment(db)
    payload, raw = event()

    assert service.process_asaas_event(payload, raw) is True

    assert db.get(Payment, payment.id).status == PaymentStatus.APPROVED
    assert db.get(Payment, payment.id).gateway_raw_response == raw


def test_same_event_id_is_processed_only_once(service, db):
    make_payment(db)
    payload, raw = event()

    assert service.process_asaas_event(payload, raw) is True
    assert service.process_asaas_event(payload, raw) is False
    assert count_events(db) == 1


def test_late_pending_event_does_not_undo_an_approved_payment(service, db):
    payment = make_payment(db, status=PaymentStatus.APPROVED)
    payload, raw = event(event_id="evt_2", event_type="PAYMENT_UPDATED", status="PENDING")

    service.process_asaas_event(payload, raw)

    assert db.get(Payment, payment.id).status == PaymentStatus.APPROVED


def test_approved_payment_can_be_refunded(service, db):
    payment = make_payment(db, status=PaymentStatus.APPROVED)
    payload, raw = event(event_id="evt_3", event_type="PAYMENT_REFUNDED", status="REFUNDED")

    service.process_asaas_event(payload, raw)

    assert db.get(Payment, payment.id).status == PaymentStatus.REFUNDED


def test_late_payment_of_an_expired_pix_approves_it(service, db):
    payment = make_payment(db, status=PaymentStatus.EXPIRED)
    payload, raw = event()

    service.process_asaas_event(payload, raw)

    assert db.get(Payment, payment.id).status == PaymentStatus.APPROVED


def test_payment_deleted_cancels_a_pending_payment(service, db):
    payment = make_payment(db)
    payload, raw = event(event_type="PAYMENT_DELETED", status="PENDING")

    service.process_asaas_event(payload, raw)

    assert db.get(Payment, payment.id).status == PaymentStatus.CANCELED


def test_payment_deleted_does_not_cancel_an_approved_payment(service, db):
    payment = make_payment(db, status=PaymentStatus.APPROVED)
    payload, raw = event(event_type="PAYMENT_DELETED", status="RECEIVED")

    service.process_asaas_event(payload, raw)

    assert db.get(Payment, payment.id).status == PaymentStatus.APPROVED


def test_event_for_unknown_payment_is_recorded_and_ignored(service, db):
    payload, raw = event(pay_id="pay_desconhecida")

    assert service.process_asaas_event(payload, raw) is True
    assert count_events(db) == 1


def test_event_without_payment_object_is_accepted(service, db):
    raw = {"id": "evt_9", "event": "TRANSFER_DONE"}

    assert service.process_asaas_event(AsaasWebhookPayload.model_validate(raw), raw) is True


def test_event_without_status_changes_nothing(service, db):
    payment = make_payment(db)
    payload, raw = event(status=None)

    service.process_asaas_event(payload, raw)

    assert db.get(Payment, payment.id).status == PaymentStatus.PENDING


def test_unknown_gateway_status_never_approves(service, db):
    payment = make_payment(db)
    payload, raw = event(status="ALGO_NOVO")

    service.process_asaas_event(payload, raw)

    assert db.get(Payment, payment.id).status == PaymentStatus.PENDING


def test_finds_payment_by_external_reference_and_adopts_gateway_id(service, db):
    """O webhook chegou antes de gravarmos o id do gateway (ou após um timeout na criação)."""
    payment = make_payment(db, status=PaymentStatus.FAILED, gateway_id=None)
    payload, raw = event(pay_id="pay_novo", ref=str(payment.id))

    service.process_asaas_event(payload, raw)

    saved = db.get(Payment, payment.id)
    assert saved.gateway_payment_id == "pay_novo"
    assert saved.status == PaymentStatus.APPROVED


def test_external_reference_pointing_to_another_charge_is_ignored(service, db):
    payment = make_payment(db, gateway_id="pay_1")
    payload, raw = event(pay_id="pay_outra", ref=str(payment.id))

    service.process_asaas_event(payload, raw)

    assert db.get(Payment, payment.id).status == PaymentStatus.PENDING
    assert db.get(Payment, payment.id).gateway_payment_id == "pay_1"


def test_malformed_external_reference_is_ignored(service, db):
    payload, raw = event(pay_id="pay_x", ref="isto-nao-e-uuid")

    assert service.process_asaas_event(payload, raw) is True
