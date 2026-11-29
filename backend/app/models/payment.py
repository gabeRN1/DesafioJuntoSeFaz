"""Model da tabela payments e enums de status e método de pagamento."""
import uuid
from datetime import datetime
from enum import StrEnum

from sqlalchemy import JSON, DateTime, Enum, ForeignKey, Integer, String, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class PaymentStatus(StrEnum):
    """Status interno do pagamento (independente do gateway)."""

    PENDING = "pending"
    APPROVED = "approved"
    DECLINED = "declined"
    EXPIRED = "expired"
    REFUNDED = "refunded"
    CANCELED = "canceled"
    FAILED = "failed"


class PaymentMethod(StrEnum):
    """Métodos de pagamento aceitos."""

    PIX = "pix"
    BOLETO = "boleto"


def _enum_values(enum_class: type[StrEnum]) -> list[str]:
    """Faz o banco guardar o valor ('pending') e não o nome ('PENDING')."""
    return [member.value for member in enum_class]


class Payment(Base):
    """Um pagamento criado na loja e acompanhado no gateway."""

    __tablename__ = "payments"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", name="fk_payments_user_id_users"), index=True
    )
    product_id: Mapped[str] = mapped_column(String(50))
    description: Mapped[str] = mapped_column(String(255))
    amount: Mapped[int] = mapped_column(Integer)  # em centavos
    currency: Mapped[str] = mapped_column(String(3), default="BRL")
    customer_name: Mapped[str] = mapped_column(String(120))
    customer_email: Mapped[str] = mapped_column(String(254))
    method: Mapped[PaymentMethod] = mapped_column(
        Enum(PaymentMethod, native_enum=False, length=20, values_callable=_enum_values)
    )
    status: Mapped[PaymentStatus] = mapped_column(
        Enum(PaymentStatus, native_enum=False, length=20, values_callable=_enum_values),
        default=PaymentStatus.PENDING,
        index=True,
    )
    gateway_payment_id: Mapped[str | None] = mapped_column(String(100), unique=True)
    # Chave enviada pelo cliente (header Idempotency-Key). O UNIQUE do banco é quem
    # garante que duas requisições simultâneas com a mesma chave criem só um pagamento.
    # Quando entrar autenticação, a unicidade passa a ser por (user_id, idempotency_key).
    idempotency_key: Mapped[str | None] = mapped_column(String(64), unique=True)
    gateway_raw_response: Mapped[dict | None] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), index=True
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )