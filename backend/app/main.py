"""Ponto de entrada da API."""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.core.errors import register_error_handlers
from app.core.config import get_settings

settings = get_settings()

app = FastAPI(title="Loja Digital - API de Pagamentos", version="0.1.0")
register_error_handlers(app)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)


@app.get("/health", tags=["health"])
def health() -> dict[str, str]:
    """Verifica se a API está de pé."""
    return {"status": "ok"}