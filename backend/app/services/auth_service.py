"""Regra de negócio de cadastro e login."""
import uuid

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import EmailAlreadyRegistered, InvalidCredentials
from app.core.security import hash_password, spend_password_check_time, verify_password
from app.models.user import User
from app.schemas.auth import RegisterRequest


def normalize_email(email: str) -> str:
    """O e-mail é guardado e comparado em minúsculas."""
    return email.strip().lower()


class AuthService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def register(self, data: RegisterRequest) -> User:
        """Cria o usuário. E-mail repetido: EmailAlreadyRegistered (inclusive em corrida)."""
        email = normalize_email(data.email)
        if self._find_by_email(email) is not None:
            raise EmailAlreadyRegistered()

        user = User(name=data.name, email=email, password_hash=hash_password(data.password))
        self.db.add(user)
        try:
            self.db.commit()
        except IntegrityError:
            # Dois cadastros simultâneos passaram da checagem acima: o UNIQUE barrou o segundo.
            self.db.rollback()
            raise EmailAlreadyRegistered() from None
        return user

    def authenticate(self, email: str, password: str) -> User:
        """Confere e-mail e senha. Qualquer falha dá o mesmo erro, no mesmo tempo."""
        user = self._find_by_email(normalize_email(email))
        if user is None:
            spend_password_check_time(password)  # não revela quais e-mails existem
            raise InvalidCredentials()
        if not verify_password(password, user.password_hash):
            raise InvalidCredentials()
        return user

    def get_user(self, user_id: uuid.UUID) -> User | None:
        return self.db.get(User, user_id)

    def _find_by_email(self, email: str) -> User | None:
        return self.db.scalar(select(User).where(User.email == email))