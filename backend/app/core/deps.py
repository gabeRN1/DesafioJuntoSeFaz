"""Dependências do FastAPI: montam o gateway, os services e o usuário autenticado para cada rota."""
import hmac
from functools import lru_cache
from typing import Annotated

from fastapi import Depends, Header
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.core.errors import Forbidden, InvalidToken, InvalidWebhookToken, WebhookNotConfigured
from app.core.security import decode_access_token
from app.gateways.asaas import AsaasGateway
from app.gateways.base import PaymentGateway
from app.models.user import User
from app.services.auth_service import AuthService
from app.services.catalog import CatalogService
from app.services.payment_service import PaymentService
from app.services.webhook_service import WebhookService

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


def get_catalog_service(db: Annotated[Session, Depends(get_db)]) -> CatalogService:
    """Um service de catálogo por requisição, com a sessão do banco."""
    return CatalogService(db)


def get_webhook_service(db: Annotated[Session, Depends(get_db)]) -> WebhookService:
    """Um service de webhook por requisição."""
    return WebhookService(db)


def verify_webhook_token(
    asaas_access_token: Annotated[str | None, Header()] = None,  # header asaas-access-token
) -> None:
    """Só aceita o webhook se o token bater. Sem token configurado, recusa tudo."""
    expected = get_settings().gateway_webhook_token.get_secret_value()
    if not expected:
        raise WebhookNotConfigured()
    if asaas_access_token is None or not hmac.compare_digest(
        asaas_access_token.encode(), expected.encode()
    ):
        raise InvalidWebhookToken()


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


def get_current_admin(user: CurrentUser) -> User:
    """Conta de operação. A permissão é do servidor: o front só pede, quem autoriza é aqui."""
    if not user.is_admin:
        raise Forbidden()
    return user


CurrentAdmin = Annotated[User, Depends(get_current_admin)]