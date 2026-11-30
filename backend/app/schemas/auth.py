"""Schemas de cadastro, login e resposta de autenticação."""
import uuid
from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, StringConstraints, field_validator

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=120)]


class RegisterRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: Name
    email: EmailStr = Field(max_length=254)
    # O tamanho mínimo pesa mais que regras de composição. O máximo evita abuso: o hash é caro.
    # repr=False: a senha não aparece em logs nem em tracebacks.
    password: str = Field(min_length=8, max_length=128, repr=False)

    @field_validator("password")
    @classmethod
    def password_not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("A senha não pode conter só espaços")
        return value


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr = Field(max_length=254)
    # Sem tamanho mínimo: o login não precisa revelar a política de senhas.
    password: str = Field(min_length=1, max_length=128, repr=False)


class UserOut(BaseModel):
    """Dados públicos do usuário. Nunca inclui a senha nem o hash."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    email: str
    created_at: datetime
    # Conta de operação. O front só usa isso para mostrar (ou não) as ações de admin:
    # quem autoriza é o servidor.
    is_admin: bool = False


class AuthOut(BaseModel):
    """Resposta de cadastro e login: o token e o usuário."""

    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int  # segundos
    user: UserOut