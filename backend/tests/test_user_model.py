"""Testes do model User."""
import pytest
from sqlalchemy import create_engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.core.database import Base
from app.models import User


@pytest.fixture
def db():
    engine = create_engine("sqlite://", poolclass=StaticPool)
    Base.metadata.create_all(engine)
    with Session(engine, expire_on_commit=False) as session:
        yield session


def make_user(email: str = "ana@example.com") -> User:
    return User(name="Ana", email=email, password_hash="$argon2id$exemplo")


def test_user_gets_id_and_created_at(db):
    user = make_user()
    db.add(user)
    db.commit()
    db.refresh(user)
    assert user.id is not None
    assert user.created_at is not None


def test_duplicate_email_is_rejected_by_the_database(db):
    db.add(make_user())
    db.commit()
    db.add(make_user())
    with pytest.raises(IntegrityError):
        db.commit()