"""Rotas de autenticação. Só recebem e respondem: a regra está no AuthService."""
from typing import Annotated

from fastapi import APIRouter, Depends, Request

from app.core.config import get_settings
from app.core.deps import CurrentUser, get_auth_service
from app.core.rate_limit import limiter
from app.core.security import create_access_token
from app.models.user import User
from app.schemas.auth import AuthOut, LoginRequest, RegisterRequest, UserOut
from app.services.auth_service import AuthService

router = APIRouter(prefix="/auth", tags=["auth"])

AuthServiceDep = Annotated[AuthService, Depends(get_auth_service)]


def _auth_response(user: User) -> AuthOut:
    """Token novo + dados do usuário."""
    return AuthOut(
        access_token=create_access_token(user.id),
        expires_in=get_settings().access_token_expire_minutes * 60,
        user=UserOut.model_validate(user),
    )


@router.post("/register", response_model=AuthOut, status_code=201)
@limiter.limit(get_settings().rate_limit_auth)
def register(request: Request, data: RegisterRequest, service: AuthServiceDep) -> AuthOut:
    """Cria a conta e já devolve o token (o usuário entra logado)."""
    return _auth_response(service.register(data))


@router.post("/login", response_model=AuthOut)
@limiter.limit(get_settings().rate_limit_auth)
def login(request: Request, data: LoginRequest, service: AuthServiceDep) -> AuthOut:
    """Entra com e-mail e senha. Erro genérico para qualquer combinação inválida."""
    return _auth_response(service.authenticate(data.email, data.password))


@router.get("/me", response_model=UserOut)
def me(user: CurrentUser) -> UserOut:
    """Dados do usuário dono do token."""
    return UserOut.model_validate(user)