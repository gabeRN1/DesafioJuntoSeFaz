"""Rate limit (slowapi) e a resposta 429 no formato padrão de erro."""
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from slowapi import Limiter
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address
from uvicorn.middleware.proxy_headers import ProxyHeadersMiddleware

from app.core.errors import error_response

# Limite por IP, guardado em memória (basta para uma instância só).
limiter = Limiter(key_func=get_remote_address)


def trust_proxy_headers(app: FastAPI, hosts: list[str]) -> None:
    """Passa a usar o IP real do cliente (X-Forwarded-For) quando a conexão vem de um proxy
    de confiança. Sem hosts, não faz nada: confiar no header sem proxy deixaria qualquer um
    forjar o IP e fugir do limite."""
    if hosts:
        app.add_middleware(ProxyHeadersMiddleware, trusted_hosts=hosts)


async def rate_limit_handler(request: Request, exc: RateLimitExceeded) -> JSONResponse:
    return error_response(
        429, "rate_limited", "Muitas tentativas em pouco tempo. Aguarde um instante e tente de novo."
    )
