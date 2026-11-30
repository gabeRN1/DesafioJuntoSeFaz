"""Ponto de entrada da API."""
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from slowapi.errors import RateLimitExceeded
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import get_settings
from app.core.database import SessionLocal
from app.core.deps import close_gateway
from app.core.errors import register_error_handlers
from app.core.rate_limit import limiter, rate_limit_handler, trust_proxy_headers
from app.routers import admin, auth, payments, products, webhooks

logger = logging.getLogger("app.main")

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    yield
    close_gateway()  # fecha o cliente HTTP do gateway ao desligar


app = FastAPI(title="Loja Digital - API de Pagamentos", version="0.1.0", lifespan=lifespan)
app.state.limiter = limiter
register_error_handlers(app)
app.add_exception_handler(RateLimitExceeded, rate_limit_handler)
trust_proxy_headers(app, settings.trusted_proxies_list)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_methods=["GET", "POST", "OPTIONS"],
    # Idempotency-Key precisa estar aqui, senão o navegador bloqueia o POST do front.
    allow_headers=["Authorization", "Content-Type", "Idempotency-Key"],
)

app.include_router(products.router)
app.include_router(payments.router)
app.include_router(auth.router)
app.include_router(admin.router)
app.include_router(webhooks.router)


@app.get("/health", tags=["health"])
def health() -> dict[str, str]:
    """Verifica se a API está de pé (é o health check do Render)."""
    return {"status": "ok"}


@app.get("/health/ready", tags=["health"])
def readiness() -> dict[str, str]:
    """Verifica se a API está de pé E o banco responde. 503 se o banco falhar."""
    try:
        with SessionLocal() as db:
            db.execute(text("SELECT 1"))
    except SQLAlchemyError:
        logger.exception("Banco indisponível")
        raise HTTPException(status_code=503, detail="banco indisponível") from None
    return {"status": "ok", "database": "ok"}
