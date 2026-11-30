FROM python:3.14-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PORT=8000

WORKDIR /app

# Usuário sem privilégios
RUN useradd --create-home appuser

# Dependências primeiro: o Docker reaproveita essa camada enquanto
# o requirements.txt não mudar, e o build fica rápido
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY --chown=appuser:appuser . .

USER appuser

EXPOSE 8000

# O Render usa esse health check para saber que o serviço está de pé.
# A porta vem do $PORT (o Render injeta a dele), por isso não é fixa.
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD ["python", "-c", "import os, urllib.request; urllib.request.urlopen('http://localhost:' + os.environ.get('PORT', '8000') + '/health').read()"]

# Na subida: migration (idempotente), catálogo e a API. O Render injeta $PORT.
CMD ["sh", "-c", "alembic upgrade head && python -m scripts.seed_products && exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers --forwarded-allow-ips='*' --workers ${WEB_CONCURRENCY:-1}"]
