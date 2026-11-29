"""Ambiente dos testes: nunca toca no banco nem no gateway reais.

As variáveis são definidas ANTES de qualquer import de app.*, porque o Settings é lido
no import.
"""
import os

os.environ["DATABASE_URL"] = "sqlite://"
os.environ["RATE_LIMIT_PAYMENTS"] = "3/minute"
os.environ["RATE_LIMIT_AUTH"] = "5/minute"
os.environ["CORS_ORIGINS"] = "http://localhost:5173"
os.environ.setdefault("SECRET_KEY", "k" * 48)
os.environ.setdefault("GATEWAY_API_KEY", "chave-de-teste")
os.environ.setdefault("GATEWAY_WEBHOOK_TOKEN", "w" * 40)