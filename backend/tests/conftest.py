"""Ambiente dos testes: nunca toca no banco, no gateway nem nos segredos reais.

As variáveis são FORÇADAS (e não só "se faltar"), porque dentro do Docker o env_file já
injeta os valores reais, inclusive vazios (ex.: GATEWAY_WEBHOOK_TOKEN=), e o setdefault
os deixaria passar. Tudo é definido ANTES de qualquer import de app.*, porque o Settings
é lido no import.
"""
import os

os.environ["DATABASE_URL"] = "sqlite://"
os.environ["SECRET_KEY"] = "k" * 48
os.environ["GATEWAY_API_KEY"] = "chave-de-teste"
os.environ["GATEWAY_WEBHOOK_TOKEN"] = "w" * 40
os.environ["RATE_LIMIT_PAYMENTS"] = "3/minute"
os.environ["RATE_LIMIT_AUTH"] = "5/minute"
os.environ["CORS_ORIGINS"] = "http://localhost:5173"
os.environ["TRUSTED_PROXIES"] = ""
