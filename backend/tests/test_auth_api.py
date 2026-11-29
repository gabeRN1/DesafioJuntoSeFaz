"""Testes das rotas /auth com SQLite em memória."""
from datetime import datetime, timedelta, timezone

import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, delete
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.core.config import get_settings
from app.core.database import Base, get_db
from app.core.rate_limit import limiter
from app.main import app
from app.models import User

REGISTER = {"name": "Ana Souza", "email": "ana@example.com", "password": "senha-segura-1"}
LOGIN = {"email": "ana@example.com", "password": "senha-segura-1"}


@pytest.fixture
def engine():
    engine = create_engine(
        "sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False}
    )
    Base.metadata.create_all(engine)
    return engine


@pytest.fixture
def client(engine):
    def override_db():
        with Session(engine, expire_on_commit=False) as session:
            yield session

    app.dependency_overrides[get_db] = override_db
    limiter.reset()  # cada teste começa com o contador zerado
    yield TestClient(app, raise_server_exceptions=False)
    app.dependency_overrides.clear()


def bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def register(client) -> dict:
    response = client.post("/auth/register", json=REGISTER)
    assert response.status_code == 201
    return response.json()


# ---------- cadastro ----------


def test_register_returns_token_and_user_without_secrets(client):
    body = register(client)
    assert body["token_type"] == "bearer"
    assert body["expires_in"] == get_settings().access_token_expire_minutes * 60
    assert body["user"]["email"] == "ana@example.com"
    assert "password" not in str(body).lower()
    assert "argon2" not in str(body)


def test_duplicate_email_returns_409(client):
    register(client)
    response = client.post("/auth/register", json={**REGISTER, "email": "ANA@example.com"})
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "email_already_registered"


@pytest.mark.parametrize(
    "override",
    [
        {"password": "curta"},
        {"password": " " * 10},
        {"email": "nao-e-email"},
        {"name": " "},
        {"role": "admin"},  # campo extra
    ],
)
def test_invalid_registration_returns_422(client, override):
    response = client.post("/auth/register", json={**REGISTER, **override})
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


def test_password_is_never_echoed_in_validation_errors(client):
    response = client.post("/auth/register", json={**REGISTER, "password": "curta"})
    assert "curta" not in response.text


# ---------- login ----------


def test_login_returns_a_working_token(client):
    register(client)
    response = client.post("/auth/login", json=LOGIN)
    assert response.status_code == 200
    token = response.json()["access_token"]
    assert client.get("/auth/me", headers=bearer(token)).json()["email"] == "ana@example.com"


def test_wrong_password_and_unknown_email_get_the_exact_same_response(client):
    register(client)
    wrong_password = client.post("/auth/login", json={**LOGIN, "password": "senha-errada"})
    unknown_email = client.post("/auth/login", json={**LOGIN, "email": "outro@example.com"})

    assert wrong_password.status_code == unknown_email.status_code == 401
    assert wrong_password.json() == unknown_email.json()
    assert wrong_password.json()["error"]["code"] == "invalid_credentials"


def test_login_rate_limit_returns_429_in_standard_format(client):
    for _ in range(5):  # conftest: 5/minute
        assert client.post("/auth/login", json=LOGIN).status_code == 401
    response = client.post("/auth/login", json=LOGIN)
    assert response.status_code == 429
    assert response.json()["error"]["code"] == "rate_limited"


# ---------- usuário atual ----------


def test_me_without_token_returns_401_with_bearer_challenge(client):
    response = client.get("/auth/me")
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "invalid_token"
    assert response.headers["www-authenticate"] == "Bearer"


@pytest.mark.parametrize("header", ["Bearer lixo", "Basic abc", "Bearer"])
def test_me_with_garbage_credentials_returns_401(client, header):
    response = client.get("/auth/me", headers={"Authorization": header})
    assert response.status_code == 401


def test_me_with_expired_token_returns_401(client):
    user_id = register(client)["user"]["id"]
    expired = jwt.encode(
        {"sub": user_id, "exp": datetime.now(timezone.utc) - timedelta(minutes=1)},
        get_settings().secret_key.get_secret_value(),
        algorithm="HS256",
    )
    assert client.get("/auth/me", headers=bearer(expired)).status_code == 401


def test_token_of_a_deleted_user_is_rejected(client, engine):
    token = register(client)["access_token"]
    with Session(engine) as session:
        session.execute(delete(User))
        session.commit()
    assert client.get("/auth/me", headers=bearer(token)).status_code == 401


def test_docs_declare_the_bearer_scheme(client):
    schemes = client.get("/openapi.json").json()["components"]["securitySchemes"]
    assert "HTTPBearer" in schemes