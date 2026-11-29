"""Testes de hash de senha e de tokens JWT."""
import uuid
from datetime import datetime, timedelta, timezone

import jwt
import pytest

from app.core.config import get_settings
from app.core.errors import InvalidToken
from app.core.security import (
    ALGORITHM,
    create_access_token,
    decode_access_token,
    hash_password,
    spend_password_check_time,
    verify_password,
)


def secret() -> str:
    return get_settings().secret_key.get_secret_value()


def token_with(payload: dict, key: str | None = None, algorithm: str = ALGORITHM) -> str:
    return jwt.encode(payload, key if key is not None else secret(), algorithm=algorithm)


def future(minutes: int = 10) -> datetime:
    return datetime.now(timezone.utc) + timedelta(minutes=minutes)


# ---------- senha ----------


def test_hash_is_not_the_password_and_verifies():
    password_hash = hash_password("minha-senha-123")
    assert "minha-senha-123" not in password_hash
    assert password_hash.startswith("$argon2id$")
    assert verify_password("minha-senha-123", password_hash)


def test_wrong_password_is_rejected():
    assert not verify_password("outra-senha", hash_password("minha-senha-123"))


def test_same_password_gets_different_hashes():
    assert hash_password("minha-senha-123") != hash_password("minha-senha-123")


def test_garbage_hash_returns_false_instead_of_raising():
    assert verify_password("qualquer", "isto-nao-e-um-hash") is False


def test_spend_password_check_time_does_not_raise():
    spend_password_check_time("qualquer-senha")


# ---------- token ----------


def test_token_roundtrip_returns_the_same_user_id():
    user_id = uuid.uuid4()
    assert decode_access_token(create_access_token(user_id)) == user_id


def test_expired_token_is_rejected():
    token = token_with({"sub": str(uuid.uuid4()), "exp": future(-1)})
    with pytest.raises(InvalidToken):
        decode_access_token(token)


def test_token_signed_with_another_key_is_rejected():
    token = token_with({"sub": str(uuid.uuid4()), "exp": future()}, key="x" * 48)
    with pytest.raises(InvalidToken):
        decode_access_token(token)


def test_token_with_alg_none_is_rejected():
    token = jwt.encode({"sub": str(uuid.uuid4()), "exp": future()}, key=None, algorithm="none")
    with pytest.raises(InvalidToken):
        decode_access_token(token)


@pytest.mark.parametrize(
    "payload",
    [
        {"exp": future()},  # sem sub
        {"sub": str(uuid.uuid4())},  # sem exp
        {"sub": "nao-e-um-uuid", "exp": future()},
    ],
)
def test_token_with_missing_or_bad_claims_is_rejected(payload):
    with pytest.raises(InvalidToken):
        decode_access_token(token_with(payload))


@pytest.mark.parametrize("garbage", ["", "abc", "a.b.c", "Bearer xyz"])
def test_garbage_token_is_rejected(garbage):
    with pytest.raises(InvalidToken):
        decode_access_token(garbage)


def test_invalid_token_error_asks_for_bearer_auth():
    assert InvalidToken.headers == {"WWW-Authenticate": "Bearer"}