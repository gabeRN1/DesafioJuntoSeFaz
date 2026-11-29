"""Resolve pagamentos "pending" sem id de gateway (processo caiu entre os dois commits).

Rode a partir de backend/ (pode ir no cron):
    python -m scripts.reconcile_payments
"""
from app.core.config import get_settings
from app.core.database import SessionLocal
from app.gateways.asaas import AsaasGateway
from app.services.payment_service import PaymentService


def main() -> None:
    settings = get_settings()
    gateway = AsaasGateway(settings.gateway_base_url, settings.gateway_api_key.get_secret_value())
    try:
        with SessionLocal() as db:
            resolved = PaymentService(db, gateway).reconcile_orphans()
    finally:
        gateway.close()
    print(f"Pagamentos órfãos resolvidos: {resolved}")


if __name__ == "__main__":
    main()
