"""Script isolado para validar a integração com o sandbox do Asaas.

Rode a partir de backend/:
    python -m scripts.asaas_smoke_test create 12345678909
    python -m scripts.asaas_smoke_test get pay_xxxxxxxx
"""
import sys
from datetime import date, timedelta

import httpx

from app.core.config import get_settings

settings = get_settings()

HEADERS = {
    "Content-Type": "application/json",
    "User-Agent": "loja-digital-desafio",
    "access_token": settings.gateway_api_key.get_secret_value(),
}


def call(client: httpx.Client, method: str, path: str, **kwargs) -> dict:
    """Faz a chamada e interrompe com a resposta do Asaas se houver erro."""
    response = client.request(method, path, **kwargs)
    print(f"{method} {path} -> {response.status_code}")
    if response.is_error:
        raise SystemExit(f"Erro do Asaas: {response.text}")
    return response.json()


def create_payment(client: httpx.Client, cpf: str) -> None:
    """Fluxo completo: cria o cliente, cria a cobrança Pix e consulta."""
    customer = call(
        client,
        "POST",
        "/customers",
        json={"name": "Cliente de Teste", "cpfCnpj": cpf, "email": "teste@example.com"},
    )
    print("Cliente:", customer["id"])

    payment = call(
        client,
        "POST",
        "/payments",
        json={
            "customer": customer["id"],
            "billingType": "PIX",
            "value": 10.00,
            "dueDate": (date.today() + timedelta(days=1)).isoformat(),
            "description": "Teste de integração",
        },
    )
    print("Cobrança:", payment["id"], "| status:", payment["status"])
    get_payment(client, payment["id"])


def get_payment(client: httpx.Client, payment_id: str) -> None:
    """Consulta uma cobrança e mostra id, status e valor."""
    payment = call(client, "GET", f"/payments/{payment_id}")
    print("Consulta:", payment["id"], "| status:", payment["status"], "| valor:", payment["value"])


def main() -> None:
    if len(sys.argv) != 3 or sys.argv[1] not in ("create", "get"):
        raise SystemExit("Uso: python -m scripts.asaas_smoke_test create <cpf> | get <payment_id>")

    action, arg = sys.argv[1], sys.argv[2]
    with httpx.Client(
        base_url=settings.gateway_base_url, headers=HEADERS, timeout=15
    ) as client:
        if action == "create":
            create_payment(client, arg)
        else:
            get_payment(client, arg)


if __name__ == "__main__":
    main()