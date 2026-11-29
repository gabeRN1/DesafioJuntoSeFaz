"""Dependências do FastAPI: montam o gateway, os services e o usuário autenticado para cada rota."""
from functools import lru_cache
from typing import Annotated

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.core.errors import InvalidToken
from app.core.security import decode_access_token
from app.gateways.asaas import AsaasGateway
from app.gateways.base import PaymentGateway
from app.models.user import User
from app.services.auth_service import AuthService
from app.services.payment_service import PaymentService

bearer_scheme = HTTPBearer(auto_error=False)


@lru_cache
def get_gateway() -> AsaasGateway:
    """Um único gateway (e um único pool de conexões HTTP) para toda a aplicação."""
    settings = get_settings()
    return AsaasGateway(
        base_url=settings.gateway_base_url,
        api_key=settings.gateway_api_key.get_secret_value(),
    )


def close_gateway() -> None:
    """Fecha o cliente HTTP ao desligar a API (só se ele chegou a ser criado)."""
    if get_gateway.cache_info().currsize:
        get_gateway().close()
        get_gateway.cache_clear()


def get_payment_service(
    db: Annotated[Session, Depends(get_db)],
    gateway: Annotated[PaymentGateway, Depends(get_gateway)],
) -> PaymentService:
    """Um service por requisição, com a sessão do banco daquela requisição."""
    return PaymentService(db, gateway)


def get_auth_service(
    db: Annotated[Session, Depends(get_db)],
) -> AuthService:
    """Um service de autenticação por requisição, com a sessão do banco."""
    return AuthService(db)


def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    db: Annotated[Session, Depends(get_db)],
) -> User:
    """Extrai e valida o token Bearer JWT, retornando o usuário autenticado."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise InvalidToken()

    user_id = decode_access_token(credentials.credentials)
    user = db.get(User, user_id)
    if user is None:
        raise InvalidToken()

    return user


CurrentUser = Annotated[User, Depends(get_current_user)]