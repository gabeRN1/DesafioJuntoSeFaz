"""Rate limit (slowapi) e a resposta 429 no formato padrão de erro."""
from fastapi import Request
from fastapi.responses import JSONResponse
from slowapi import Limiter
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

from app.core.errors import error_response

# Limite por IP, guardado em memória (basta para uma instância só).
limiter = Limiter(key_func=get_remote_address)


async def rate_limit_handler(request: Request, exc: RateLimitExceeded) -> JSONResponse:
    return error_response(
        429, "rate_limited", "Muitas tentativas em pouco tempo. Aguarde um instante e tente de novo."
    )
