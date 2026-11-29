"""Hash de senha (Argon2id) e tokens JWT."""
import uuid
from datetime import datetime, timedelta, timezone

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

from app.core.config import get_settings
from app.core.errors import InvalidToken

ALGORITHM = "HS256"

_hasher = PasswordHasher()  # Argon2id com os parâmetros padrão da biblioteca
_dummy_hash: str | None = None


def hash_password(password: str) -> str:
    """Gera o hash Argon2id (com sal aleatório embutido) para guardar no banco."""
    return _hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    """Confere a senha. Hash inválido ou senha errada: False, nunca uma exceção."""
    try:
        return _hasher.verify(password_hash, password)
    except (VerificationError, InvalidHashError):
        return False


def spend_password_check_time(password: str) -> None:
    """Gasta o mesmo tempo de uma verificação real.

    Usado quando o e-mail não existe, para que o tempo de resposta não revele quais
    e-mails estão cadastrados.
    """
    global _dummy_hash
    if _dummy_hash is None:
        _dummy_hash = _hasher.hash("senha-que-nunca-sera-usada")
    verify_password(password, _dummy_hash)


def create_access_token(user_id: uuid.UUID) -> str:
    """Token JWT assinado, com expiração curta (ACCESS_TOKEN_EXPIRE_MINUTES)."""
    settings = get_settings()
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user_id),
        "iat": now,
        "exp": now + timedelta(minutes=settings.access_token_expire_minutes),
    }
    return jwt.encode(payload, settings.secret_key.get_secret_value(), algorithm=ALGORITHM)


def decode_access_token(token: str) -> uuid.UUID:
    """Valida o token e devolve o id do usuário. Qualquer problema vira InvalidToken."""
    try:
        payload = jwt.decode(
            token,
            get_settings().secret_key.get_secret_value(),
            algorithms=[ALGORITHM],  # fixo: recusa "alg: none" e troca de algoritmo
            options={"require": ["exp", "sub"]},
        )
        return uuid.UUID(payload["sub"])
    except (jwt.PyJWTError, ValueError):
        raise InvalidToken() from None