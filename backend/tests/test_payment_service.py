"""Testes do PaymentService com um gateway falso e um SQLite em memória."""
import uuid
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.core.database import Base
from app.core.errors import GatewayError, IdempotencyConflict, PaymentNotFound, ProductNotFound
from app.gateways.base import GatewayPayment
from app.models.payment import Payment, PaymentMethod, PaymentStatus
from app.models.user import User
from app.schemas.payment import PaymentCreate
from app.services.payment_service import PaymentService
from tests.fakes import FakeGateway, seed_test_products


@pytest.fixture
def db():
    engine = create_engine("sqlite://", poolclass=StaticPool)
    Base.metadata.create_all(engine)
    with Session(engine, expire_on_commit=False) as session:
        seed_test_products(session)
        yield session


@pytest.fixture
def user(db) -> User:
    u = User(id=uuid.uuid4(), name="Ana Souza", email="ana@example.com", password_hash="hash")
    db.add(u)
    db.commit()
    return u


@pytest.fixture
def other_user(db) -> User:
    u = User(id=uuid.uuid4(), name="Bruno Lima", email="bruno@example.com", password_hash="hash")
    db.add(u)
    db.commit()
    return u


@pytest.fixture
def gateway():
    return FakeGateway()


@pytest.fixture
def service(db, gateway):
    return PaymentService(db, gateway)


def payload(**overrides) -> PaymentCreate:
    data = {
        "product_id": "hades",
        "customer_name": "Ana Souza",
        "customer_email": "ana@example.com",
        "customer_cpf": "12345678909",
        "method": "pix",
    }
    return PaymentCreate(**{**data, **overrides})


def saved_payments(db) -> list[Payment]:
    return list(db.scalars(select(Payment)).all())


# ---------- criação ----------


def test_create_uses_catalog_price_and_saves_gateway_data(service, gateway, db, user):
    result = service.create_payment(payload(), user.id)
    payment = result.payment

    assert payment.user_id == user.id
    assert payment.amount == 5990  # preço do catálogo, não do cliente
    assert payment.description == "Hades"
    assert payment.status == PaymentStatus.PENDING
    assert payment.gateway_payment_id == "pay_1"
    assert payment.gateway_raw_response == {"id": "pay_1"}
    assert len(saved_payments(db)) == 1


def test_create_sends_server_values_and_reference_to_gateway(service, gateway, user):
    payment = service.create_payment(payload(), user.id).payment
    request = gateway.last_request

    assert request.amount == 5990
    assert request.external_reference == str(payment.id)
    assert request.customer_cpf == "12345678909"


def test_create_returns_pix_qr_code_for_pending_pix(service, user):
    assert service.create_payment(payload(), user.id).pix.copy_paste == "PIX-COPIA-E-COLA"


def test_inactive_product_does_not_call_gateway_or_save(service, gateway, db, user):
    with pytest.raises(ProductNotFound):
        service.create_payment(payload(product_id="jogo-inativo"), user.id)
    assert gateway.create_calls == 0
    assert saved_payments(db) == []


def test_unknown_product_does_not_call_gateway_or_save(service, gateway, db, user):
    with pytest.raises(ProductNotFound):
        service.create_payment(payload(product_id="nao-existe"), user.id)
    assert gateway.last_request is None
    assert saved_payments(db) == []


def test_gateway_error_marks_payment_as_failed_and_reraises(service, gateway, db, user):
    gateway.create_error = GatewayError(detail="timeout")
    with pytest.raises(GatewayError):
        service.create_payment(payload(), user.id)

    [payment] = saved_payments(db)
    assert payment.status == PaymentStatus.FAILED
    assert payment.gateway_payment_id is None


def test_qr_code_failure_does_not_fail_the_payment(service, gateway, user):
    gateway.qr_error = GatewayError(detail="qr fora do ar")
    result = service.create_payment(payload(), user.id)
    assert result.pix is None
    assert result.payment.status == PaymentStatus.PENDING


def test_boleto_does_not_fetch_qr_code(service, gateway, user):
    result = service.create_payment(payload(method="boleto"), user.id)
    assert result.pix is None
    assert gateway.qr_calls == 0


# ---------- consulta e isolamento por usuário ----------


def test_get_unknown_payment_raises(service, user):
    with pytest.raises(PaymentNotFound):
        service.get_payment(uuid.uuid4(), user.id)


def test_get_another_users_payment_raises_not_found(service, user, other_user):
    payment = service.create_payment(payload(), user.id).payment

    with pytest.raises(PaymentNotFound):
        service.get_payment(payment.id, other_user.id)


def test_get_pending_payment_refreshes_status_from_gateway(service, gateway, db, user):
    payment = service.create_payment(payload(), user.id).payment
    gateway.get_result = GatewayPayment("pay_1", PaymentStatus.APPROVED, {"status": "RECEIVED"})

    result = service.get_payment(payment.id, user.id)

    assert result.payment.status == PaymentStatus.APPROVED
    assert db.get(Payment, payment.id).gateway_raw_response == {"status": "RECEIVED"}
    assert result.pix is None  # pago: não precisa mais de QR Code


def test_get_approved_payment_does_not_call_gateway(service, gateway, user):
    gateway.create_result = GatewayPayment("pay_1", PaymentStatus.APPROVED, {})
    payment = service.create_payment(payload(), user.id).payment

    service.get_payment(payment.id, user.id)

    assert gateway.get_calls == 0


def test_expired_payment_is_refreshed_because_pix_can_be_paid_late(service, gateway, user):
    gateway.create_result = GatewayPayment("pay_1", PaymentStatus.EXPIRED, {})
    payment = service.create_payment(payload(), user.id).payment
    gateway.get_result = GatewayPayment("pay_1", PaymentStatus.APPROVED, {})

    assert service.get_payment(payment.id, user.id).payment.status == PaymentStatus.APPROVED


def test_gateway_down_on_refresh_keeps_saved_status(service, gateway, user):
    payment = service.create_payment(payload(), user.id).payment
    gateway.get_error = GatewayError(detail="fora do ar")

    result = service.get_payment(payment.id, user.id)

    assert result.payment.status == PaymentStatus.PENDING


# ---------- histórico ----------


def test_list_is_newest_first_with_pagination(service, gateway, db, user):
    for i in range(5):
        # cada pagamento tem um id de gateway próprio (a coluna é unique)
        gateway.create_result = GatewayPayment(f"pay_{i}", PaymentStatus.PENDING, {})
        service.create_payment(payload(), user.id)

    # datas explícitas: pay_4 é o mais recente e pay_0 o mais antigo
    ordered = sorted(saved_payments(db), key=lambda p: p.gateway_payment_id)
    for minutes, payment in enumerate(ordered):
        payment.created_at = datetime(2026, 1, 1, 12, 0) + timedelta(minutes=minutes)
    db.commit()
    newest_first = [p.id for p in reversed(ordered)]

    page1, total = service.list_payments(user.id, page=1, page_size=2)
    page3, _ = service.list_payments(user.id, page=3, page_size=2)

    assert total == 5
    assert [p.id for p in page1] == newest_first[:2]
    assert [p.id for p in page3] == newest_first[4:]


def test_list_isolates_payments_by_user(service, gateway, user, other_user):
    gateway.create_result = GatewayPayment("pay_1", PaymentStatus.PENDING, {})
    service.create_payment(payload(), user.id)
    gateway.create_result = GatewayPayment("pay_2", PaymentStatus.PENDING, {})
    service.create_payment(payload(), other_user.id)

    items_a, total_a = service.list_payments(user.id, page=1, page_size=10)
    items_b, total_b = service.list_payments(other_user.id, page=1, page_size=10)

    assert total_a == 1 and len(items_a) == 1
    assert total_b == 1 and len(items_b) == 1
    assert items_a[0].id != items_b[0].id


# ---------- idempotência ----------


def test_same_key_returns_same_payment_and_charges_once(service, gateway, db, user):
    first = service.create_payment(payload(), user.id, idempotency_key="chave-12345678").payment
    second = service.create_payment(payload(), user.id, idempotency_key="chave-12345678").payment

    assert second.id == first.id
    assert gateway.create_calls == 1
    assert len(saved_payments(db)) == 1


def test_different_users_can_use_same_idempotency_key(service, gateway, db, user, other_user):
    gateway.create_result = GatewayPayment("pay_u1", PaymentStatus.PENDING, {})
    first = service.create_payment(payload(), user.id, idempotency_key="chave-12345678").payment

    gateway.create_result = GatewayPayment("pay_u2", PaymentStatus.PENDING, {})
    second = service.create_payment(
        payload(), other_user.id, idempotency_key="chave-12345678"
    ).payment

    assert first.id != second.id
    assert gateway.create_calls == 2
    assert len(saved_payments(db)) == 2


def test_different_keys_create_different_payments(service, gateway, db, user):
    gateway.create_result = GatewayPayment("pay_a", PaymentStatus.PENDING, {})
    service.create_payment(payload(), user.id, idempotency_key="chave-aaaaaaaa")
    gateway.create_result = GatewayPayment("pay_b", PaymentStatus.PENDING, {})
    service.create_payment(payload(), user.id, idempotency_key="chave-bbbbbbbb")

    assert gateway.create_calls == 2
    assert len(saved_payments(db)) == 2


def test_same_key_with_different_request_is_conflict(service, gateway, user):
    service.create_payment(payload(), user.id, idempotency_key="chave-12345678")

    with pytest.raises(IdempotencyConflict):
        service.create_payment(
            payload(product_id="celeste"), user.id, idempotency_key="chave-12345678"
        )
    assert gateway.create_calls == 1


def test_without_key_each_call_charges(service, gateway, db, user):
    gateway.create_result = GatewayPayment("pay_a", PaymentStatus.PENDING, {})
    service.create_payment(payload(), user.id)
    gateway.create_result = GatewayPayment("pay_b", PaymentStatus.PENDING, {})
    service.create_payment(payload(), user.id)

    assert gateway.create_calls == 2


def test_race_on_unique_key_returns_existing_instead_of_failing(
    service, gateway, db, user, monkeypatch
):
    """Simula a corrida: a checagem prévia não vê o registro, mas o UNIQUE barra o insert."""
    first = service.create_payment(payload(), user.id, idempotency_key="chave-12345678").payment

    real_find = service._find_by_key
    state = {"first_call": True}

    def racing_find(uid, key):
        if state["first_call"]:
            state["first_call"] = False
            return None  # a primeira checagem "perde" a corrida
        return real_find(uid, key)

    monkeypatch.setattr(service, "_find_by_key", racing_find)

    second = service.create_payment(payload(), user.id, idempotency_key="chave-12345678").payment

    assert second.id == first.id
    assert gateway.create_calls == 1
    assert len(saved_payments(db)) == 1


# ---------- pagamentos órfãos (pending sem id de gateway) ----------


def make_orphan(db, user_id: uuid.UUID, minutes_old: int) -> Payment:
    payment = Payment(
        id=uuid.uuid4(),
        user_id=user_id,
        product_id="hades",
        description="Hades",
        amount=5990,
        currency="BRL",
        customer_name="Ana Souza",
        customer_email="ana@example.com",
        method=PaymentMethod.PIX,
        status=PaymentStatus.PENDING,
        created_at=datetime.now(timezone.utc) - timedelta(minutes=minutes_old),
    )
    db.add(payment)
    db.commit()
    return payment


def test_recent_orphan_is_left_alone(service, gateway, db, user):
    orphan = make_orphan(db, user.id, minutes_old=0)  # a requisição original ainda pode estar rodando

    result = service.get_payment(orphan.id, user.id)

    assert result.payment.status == PaymentStatus.PENDING
    assert gateway.find_calls == 0


def test_old_orphan_found_in_gateway_adopts_its_id_and_status(service, gateway, db, user):
    orphan = make_orphan(db, user.id, minutes_old=10)
    gateway.find_result = GatewayPayment("pay_9", PaymentStatus.APPROVED, {"id": "pay_9"})

    result = service.get_payment(orphan.id, user.id)

    assert result.payment.gateway_payment_id == "pay_9"
    assert result.payment.status == PaymentStatus.APPROVED
    assert db.get(Payment, orphan.id).gateway_raw_response == {"id": "pay_9"}


def test_old_orphan_unknown_to_gateway_becomes_failed(service, gateway, db, user):
    orphan = make_orphan(db, user.id, minutes_old=10)
    gateway.find_result = None

    assert service.get_payment(orphan.id, user.id).payment.status == PaymentStatus.FAILED
    assert gateway.find_calls == 1


def test_orphan_recovery_survives_gateway_down(service, gateway, db, user):
    orphan = make_orphan(db, user.id, minutes_old=10)
    gateway.find_error = GatewayError(detail="fora do ar")

    assert service.get_payment(orphan.id, user.id).payment.status == PaymentStatus.PENDING


def test_reconcile_orphans_resolves_only_old_ones(service, gateway, db, user):
    old = make_orphan(db, user.id, minutes_old=10)
    recent = make_orphan(db, user.id, minutes_old=0)
    gateway.find_result = None

    assert service.reconcile_orphans() == 1
    assert db.get(Payment, old.id).status == PaymentStatus.FAILED
    assert db.get(Payment, recent.id).status == PaymentStatus.PENDING