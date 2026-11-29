"""Testes do contrato PaymentGateway e dos objetos trocados com o gateway."""
import pytest

from app.gateways.base import GatewayPaymentRequest, PaymentGateway
from app.models.payment import PaymentMethod


def test_interface_cannot_be_instantiated():
    with pytest.raises(TypeError):
        PaymentGateway()


def test_gateway_missing_a_method_cannot_be_instantiated():
    class Incomplete(PaymentGateway):
        def create_payment(self, request):
            ...

    with pytest.raises(TypeError):
        Incomplete()


def test_request_hides_cpf_and_is_immutable():
    request = GatewayPaymentRequest(
        amount=1990,
        description="E-book",
        method=PaymentMethod.PIX,
        customer_name="Ana",
        customer_email="ana@example.com",
        customer_cpf="12345678909",
        external_reference="abc",
    )
    assert "12345678909" not in repr(request)
    with pytest.raises(AttributeError):
        request.amount = 1