"""Schema de saída do catálogo de jogos."""
from pydantic import BaseModel, ConfigDict


class ProductOut(BaseModel):
    """Jogo do catálogo."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    description: str
    amount: int  # centavos
    currency: str
    genre: str
    platform: str
    release_year: int | None = None
    cover_url: str | None = None
