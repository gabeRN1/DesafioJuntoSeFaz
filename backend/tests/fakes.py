"""Gateway falso compartilhado pelos testes: devolve o que o teste configurar."""
from app.gateways.base import GatewayPayment, PaymentGateway, PixQrCode
from app.models.payment import PaymentStatus


class FakeGateway(PaymentGateway):
    """Gateway de mentira: devolve o que o teste configurar e registra as chamadas."""

    def __init__(self):
        self.create_result = GatewayPayment("pay_1", PaymentStatus.PENDING, {"id": "pay_1"})
        self.create_error = None
        self.get_result = GatewayPayment("pay_1", PaymentStatus.PENDING, {"id": "pay_1"})
        self.get_error = None
        self.qr = PixQrCode("aW1n", "PIX-COPIA-E-COLA", None)
        self.qr_error = None
        self.find_result = None
        self.find_error = None
        self.last_request = None
        self.get_calls = 0
        self.qr_calls = 0
        self.create_calls = 0
        self.find_calls = 0

    def create_payment(self, request):
        self.create_calls += 1
        self.last_request = request
        if self.create_error:
            raise self.create_error
        return self.create_result

    def get_payment(self, gateway_payment_id):
        self.get_calls += 1
        if self.get_error:
            raise self.get_error
        return self.get_result

    def find_payment_by_reference(self, external_reference):
        self.find_calls += 1
        if self.find_error:
            raise self.find_error
        return self.find_result

    def get_pix_qr_code(self, gateway_payment_id):
        self.qr_calls += 1
        if self.qr_error:
            raise self.qr_error
        return self.qr


def seed_test_products(session) -> None:
    """Catálogo pequeno e previsível para os testes (2 ativos e 1 fora de venda)."""
    from app.models.product import Product

    session.add_all(
        [
            Product(id="hades", name="Hades", description="Roguelike de ação.",
                    amount=5990, genre="Roguelike", release_year=2020),
            Product(id="celeste", name="Celeste", description="Plataforma de precisão.",
                    amount=3990, genre="Plataforma", release_year=2018),
            Product(id="jogo-inativo", name="Jogo Inativo", description="Fora de venda.",
                    amount=1000, genre="Teste", active=False),
        ]
    )
    session.commit()
