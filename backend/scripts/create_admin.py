"""Cria (ou promove) uma conta de administração no servidor.

Uso, dentro de backend/:
    python -m scripts.create_admin admin@exemplo.com "uma senha forte"
    python -m scripts.create_admin admin@exemplo.com "outra senha" --promover

O front não cria conta de operação: quem tem permissão é o servidor, e a conta
nasce aqui (no banco do servidor), não no navegador.

Se o e-mail já existir, o script só promove a conta para is_admin=true, sem
tocar na senha.
"""
import argparse
import sys

from sqlalchemy import select

from app.core.database import SessionLocal
from app.core.security import hash_password
from app.models.user import User
from app.services.auth_service import normalize_email


def main() -> int:
    parser = argparse.ArgumentParser(description="Cria/promove uma conta de administração.")
    parser.add_argument("email", help="e-mail da conta de operação")
    parser.add_argument("password", help="senha (mínimo de 8 caracteres)")
    parser.add_argument(
        "--promover",
        action="store_true",
        help="se a conta já existir, só promove para administração (sem trocar a senha)",
    )
    args = parser.parse_args()

    if len(args.password) < 8:
        print("A senha precisa de pelo menos 8 caracteres.", file=sys.stderr)
        return 1

    email = normalize_email(args.email)
    with SessionLocal() as db:
        existing = db.scalar(select(User).where(User.email == email))
        if existing is not None:
            if not args.promover:
                print(
                    f"Já existe uma conta com {email}. Use --promover para torná-la admin.",
                    file=sys.stderr,
                )
                return 1
            existing.is_admin = True
            db.commit()
            print(f"Conta {email} promovida a administração.")
            return 0

        user = User(
            name="Operação",
            email=email,
            password_hash=hash_password(args.password),
            is_admin=True,
        )
        db.add(user)
        db.commit()
        print(f"Conta de administração criada: {email}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
