"""Testes do schema de criação de pagamento (validação de entrada)."""
import pytest
from pydantic import ValidationError

from app.models.payment import PaymentMethod
from app.schemas.payment import PaymentCreate

VALID = {
    "product_id": "ebook",
    "customer_name": "Ana Souza",
    "customer_email": "ana@example.com",
    "customer_cpf": "123.456.789-09",
    "method": "pix",
}


def make(**overrides) -> PaymentCreate:
    return PaymentCreate(**{**VALID, **overrides})


def test_valid_payload_normalizes_cpf_and_name():
    payment = make(customer_name="  Ana Souza ", customer_cpf="123.456.789-09")
    assert payment.customer_cpf == "12345678909"
    assert payment.customer_name == "Ana Souza"


def test_cpf_without_mask_is_accepted():
    assert make(customer_cpf="12345678909").customer_cpf == "12345678909"


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("customer_cpf", "12345678900"),  # dígito verificador errado
        ("customer_cpf", "11111111111"),  # sequência repetida
        ("customer_cpf", "abc45678909"),  # letras
        ("customer_email", "nao-e-email"),
        ("customer_name", "   "),
        ("method", "cartao"),  # método não suportado
    ],
)
def test_invalid_fields_are_rejected(field, value):
    with pytest.raises(ValidationError) as exc:
        make(**{field: value})
    assert exc.value.errors()[0]["loc"] == (field,)


def test_amount_sent_by_client_is_rejected():
    """O valor é calculado no servidor: enviar 'amount' deve falhar."""
    with pytest.raises(ValidationError) as exc:
        make(amount=1)
    assert exc.value.errors()[0]["type"] == "extra_forbidden"


def test_cpf_is_not_exposed_in_repr():
    assert "12345678909" not in repr(make())


# ---------- billingType (apelido no vocabulário do gateway) ----------


def test_billing_type_alone_defines_the_method():
    payload = {**VALID, "billingType": "PIX"}
    payload.pop("method")
    assert PaymentCreate(**payload).payment_method == PaymentMethod.PIX


@pytest.mark.parametrize(
    ("billing_type", "expected"),
    [("PIX", PaymentMethod.PIX), ("BOLETO", PaymentMethod.BOLETO)],
)
def test_billing_type_values_are_mapped(billing_type, expected):
    payload = {**VALID}
    payload.pop("method")
    payload["billingType"] = billing_type
    assert PaymentCreate(**payload).payment_method == expected


def test_method_and_billing_type_can_agree():
    payload = make(billingType="PIX")
    assert payload.payment_method == PaymentMethod.PIX


def test_method_and_billing_type_cannot_disagree():
    with pytest.raises(ValidationError):
        make(billingType="BOLETO")


def test_method_is_required_one_way_or_another():
    payload = {**VALID}
    payload.pop("method")
    with pytest.raises(ValidationError):
        PaymentCreate(**payload)


def test_unknown_billing_type_is_rejected():
    with pytest.raises(ValidationError):
        make(billingType="CARTAO")