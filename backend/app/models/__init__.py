"""Importa os models para que o Alembic os enxergue em Base.metadata."""
from app.models.payment import Payment, PaymentMethod, PaymentStatus
from app.models.product import Product
from app.models.user import User
from app.models.webhook_event import WebhookEvent

__all__ = ["Payment", "PaymentMethod", "PaymentStatus", "Product", "User", "WebhookEvent"]
