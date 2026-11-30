"""Cria (ou promove) uma conta de administração no servidor.

Uso, dentro de backend/:
    python -m scripts.create_admin admin@exemplo.com "uma senha forte"
    python -m scripts.create_admin admin@exemplo.com "outra senha" --promover
    python -m scripts.create_admin admin@exemplo.com "nova senha" --redefinir-senha

O front não cria conta de operação: quem tem permissão é o servidor, e a conta
nasce aqui (no banco do servidor), não no navegador.

Se o e-mail já existir, o script só promove a conta para is_admin=true, sem
tocar na senha — a não ser que --redefinir-senha seja usado, que troca a senha
da conta existente.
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
    parser.add_argument(
        "--redefinir-senha",
        action="store_true",
        help="troca a senha da conta existente (a senha é o único hash no banco)",
    )
    args = parser.parse_args()

    if len(args.password) < 8:
        print("A senha precisa ter pelo menos 8 caracteres.", file=sys.stderr)
        return 1

    email = normalize_email(args.email)
    with SessionLocal() as db:
        existing = db.scalar(select(User).where(User.email == email))
        if existing is not None:
            if args.redefinir_senha:
                existing.password_hash = hash_password(args.password)
                if not existing.is_admin:
                    existing.is_admin = True
                db.commit()
                print(f"Senha da conta {email} redefinida (e promovida a administração).")
                return 0
            if not args.promover:
                print(
                    f"Já existe uma conta com {email}. Use --promover para torná-la admin "
                    "ou --redefinir-senha para trocar a senha.",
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
