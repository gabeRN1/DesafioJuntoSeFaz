"""Testes do AuthService com SQLite em memória."""
import uuid

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

import app.services.auth_service as auth_module
from app.core.database import Base
from app.core.errors import EmailAlreadyRegistered, InvalidCredentials
from app.models import User
from app.schemas.auth import RegisterRequest
from app.services.auth_service import AuthService


@pytest.fixture
def db():
    engine = create_engine("sqlite://", poolclass=StaticPool)
    Base.metadata.create_all(engine)
    with Session(engine, expire_on_commit=False) as session:
        yield session


@pytest.fixture
def service(db):
    return AuthService(db)


def register_data(**overrides) -> RegisterRequest:
    data = {"name": "Ana Souza", "email": "ana@example.com", "password": "senha-segura-1"}
    return RegisterRequest(**{**data, **overrides})


def test_register_saves_hash_never_the_password(service, db):
    user = service.register(register_data())
    assert user.password_hash != "senha-segura-1"
    assert user.password_hash.startswith("$argon2id$")
    assert len(db.scalars(select(User)).all()) == 1


def test_register_normalizes_email_to_lowercase(service):
    assert service.register(register_data(email="Ana@Example.COM")).email == "ana@example.com"


def test_duplicate_email_is_rejected_even_with_different_case(service):
    service.register(register_data())
    with pytest.raises(EmailAlreadyRegistered):
        service.register(register_data(email="ANA@example.com"))


def test_simultaneous_registration_is_caught_by_the_unique_constraint(service, monkeypatch):
    service.register(register_data())
    # simula a corrida: a checagem prévia não enxerga o usuário que acabou de ser criado
    monkeypatch.setattr(service, "_find_by_email", lambda email: None)
    with pytest.raises(EmailAlreadyRegistered):
        service.register(register_data())


def test_authenticate_with_correct_password(service):
    created = service.register(register_data())
    assert service.authenticate("ana@example.com", "senha-segura-1").id == created.id


def test_authenticate_ignores_email_case(service):
    service.register(register_data())
    assert service.authenticate("ANA@EXAMPLE.com", "senha-segura-1") is not None


def test_wrong_password_is_rejected(service):
    service.register(register_data())
    with pytest.raises(InvalidCredentials):
        service.authenticate("ana@example.com", "senha-errada")


def test_unknown_email_is_rejected_after_spending_hash_time(service, monkeypatch):
    calls = []
    monkeypatch.setattr(auth_module, "spend_password_check_time", calls.append)
    with pytest.raises(InvalidCredentials):
        service.authenticate("ninguem@example.com", "qualquer-senha")
    assert calls == ["qualquer-senha"]


def test_get_user_returns_none_for_unknown_id(service):
    assert service.get_user(uuid.uuid4()) is None