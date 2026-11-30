"""Schemas de entrada e saída da API de pagamentos (validação com Pydantic)."""
import re
import uuid
from datetime import datetime
from typing import Annotated, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)

from app.models.payment import PaymentMethod, PaymentStatus

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=120)]

# billingType (PIX/BOLETO) -> método interno (pix/boleto).
BILLING_TYPE_TO_METHOD: dict[str, PaymentMethod] = {
    "PIX": PaymentMethod.PIX,
    "BOLETO": PaymentMethod.BOLETO,
}


def _is_valid_cpf(digits: str) -> bool:
    """Valida os dois dígitos verificadores do CPF (só números, 11 dígitos)."""
    if len(digits) != 11 or digits == digits[0] * 11:
        return False
    for size in (9, 10):
        weights = range(size + 1, 1, -1)
        total = sum(int(d) * w for d, w in zip(digits[:size], weights))
        if (total * 10) % 11 % 10 != int(digits[size]):
            return False
    return True


class PaymentCreate(BaseModel):
    """Dados que o cliente envia. O valor NÃO está aqui: o servidor calcula."""

    # extra="forbid": se o front mandar "amount" (ou qualquer campo extra), a API recusa.
    model_config = ConfigDict(extra="forbid")

    product_id: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50)]
    customer_name: Name
    customer_email: EmailStr = Field(max_length=254)
    # repr=False: o CPF não aparece em logs nem em tracebacks. Também não é salvo no banco.
    customer_cpf: str = Field(repr=False)
    method: PaymentMethod | None = None
    # billingType é o nome que o gateway usa (PIX/BOLETO). Aceito como apelido de
    # "method": quem manda os dois tem que mandar o mesmo método.
    billingType: Literal["PIX", "BOLETO"] | None = None

    @field_validator("customer_cpf")
    @classmethod
    def validate_cpf(cls, value: str) -> str:
        """Aceita '123.456.789-09' ou só números; devolve só números."""
        digits = re.sub(r"[.\-\s]", "", value)
        if not digits.isdigit() or not _is_valid_cpf(digits):
            raise ValueError("CPF inválido")
        return digits

    @model_validator(mode="after")
    def check_method(self) -> "PaymentCreate":
        """Exige o método (pelo nome da loja ou pelo nome do gateway) e não aceita os dois
        se discordarem."""
        if self.method is None and self.billingType is None:
            raise ValueError("Escolha Pix ou boleto")
        if self.method is not None and self.billingType is not None:
            if BILLING_TYPE_TO_METHOD[self.billingType] != self.method:
                raise ValueError("method e billingType não podem ser diferentes")
        return self

    @property
    def payment_method(self) -> PaymentMethod:
        """O método do pagamento, venha ele de "method" ou de "billingType"."""
        if self.method is not None:
            return self.method
        assert self.billingType is not None  # garantido pelo validator
        return BILLING_TYPE_TO_METHOD[self.billingType]


class PaymentOut(BaseModel):
    """Pagamento devolvido pela API. Sem CPF, sem resposta crua do gateway."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    product_id: str
    description: str
    amount: int  # centavos
    currency: str
    customer_name: str
    customer_email: str
    method: PaymentMethod
    status: PaymentStatus
    created_at: datetime
    updated_at: datetime


class PaymentListOut(BaseModel):
    """Página do histórico de pagamentos."""

    items: list[PaymentOut]
    total: int
    page: int
    page_size: int


class PixOut(BaseModel):
    """Dados para pagar um Pix (buscados no gateway, nunca salvos)."""

    image_base64: str
    copy_paste: str
    expiration_date: str | None = None


class PaymentDetailOut(PaymentOut):
    """Pagamento com os dados de Pix, quando há um Pix aguardando pagamento."""

    pix: PixOut | None = None