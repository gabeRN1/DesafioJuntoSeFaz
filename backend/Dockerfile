FROM python:3.14-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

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


CMD ["sh", "-c", "alembic upgrade head && python -m scripts.seed_products && exec uvicorn app.main:app --host 0.0.0.0 --port 8000"]
