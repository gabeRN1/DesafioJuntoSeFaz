"""Model da tabela products: o catálogo de jogos da loja."""
from datetime import datetime

from sqlalchemy import Boolean, CheckConstraint, DateTime, Integer, String, func, true
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class Product(Base):
    """Um jogo à venda. É daqui que sai o valor cobrado: nunca do cliente."""

    __tablename__ = "products"
    __table_args__ = (CheckConstraint("amount > 0", name="ck_products_amount_positive"),)

    # Slug legível (ex.: "hades"). Também é o product_id que o front envia no checkout.
    id: Mapped[str] = mapped_column(String(50), primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    description: Mapped[str] = mapped_column(String(500))
    amount: Mapped[int] = mapped_column(Integer)  # em centavos
    currency: Mapped[str] = mapped_column(String(3), default="BRL", server_default="BRL")
    genre: Mapped[str] = mapped_column(String(40))
    platform: Mapped[str] = mapped_column(String(30), default="PC", server_default="PC")
    release_year: Mapped[int | None] = mapped_column(Integer)
    cover_url: Mapped[str | None] = mapped_column(String(500))
    # Jogo tirado de venda: some da vitrine e não pode mais ser comprado, mas continua no banco
    # (os pagamentos antigos guardam o próprio nome e valor, então o histórico não muda).
    active: Mapped[bool] = mapped_column(Boolean, default=True, server_default=true())
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
