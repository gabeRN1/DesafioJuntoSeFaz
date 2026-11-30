"""Erros de domínio e handlers que devolvem sempre o mesmo JSON padronizado.

Formato: {"error": {"code": "...", "message": "..."}}
Nunca devolvemos stack trace nem o valor que o cliente enviou.
"""
import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

logger = logging.getLogger("app.errors")


class AppError(Exception):
    """Base dos erros previstos da aplicação."""

    status_code = 500
    code = "internal_error"
    message = "Erro interno. Tente novamente mais tarde."
    headers: dict[str, str] | None = None

    def __init__(self, message: str | None = None, *, detail: str | None = None) -> None:
        self.message = message or self.message
        self.detail = detail  # só para log; nunca vai para o cliente
        super().__init__(self.message)


class ProductNotFound(AppError):
    status_code = 404
    code = "product_not_found"
    message = "Produto não encontrado."


class PaymentNotFound(AppError):
    status_code = 404
    code = "payment_not_found"
    message = "Pagamento não encontrado."


class IdempotencyConflict(AppError):
    """Mesma Idempotency-Key reaproveitada com dados diferentes."""

    status_code = 409
    code = "idempotency_conflict"
    message = "Esta chave de idempotência já foi usada em outro pedido."


class InvalidCredentials(AppError):
    """Login recusado. A mensagem é a mesma para e-mail inexistente e senha errada."""

    status_code = 401
    code = "invalid_credentials"
    message = "E-mail ou senha incorretos."


class InvalidToken(AppError):
    """Token ausente, malformado, adulterado ou expirado."""

    status_code = 401
    code = "invalid_token"
    message = "Sessão inválida ou expirada. Entre novamente."
    headers = {"WWW-Authenticate": "Bearer"}


class EmailAlreadyRegistered(AppError):
    status_code = 409
    code = "email_already_registered"
    message = "Este e-mail já está cadastrado."


class GatewayError(AppError):
    """Falha ao falar com o gateway (rede, timeout, resposta inválida ou recusa da API)."""

    status_code = 502
    code = "gateway_error"
    message = "Não foi possível processar o pagamento agora. Tente novamente."

    def __init__(
        self,
        message: str | None = None,
        *,
        detail: str | None = None,
        upstream_status: int | None = None,
    ) -> None:
        super().__init__(message, detail=detail)
        # Status devolvido pelo gateway (404 = recurso ainda não pronto, por exemplo).
        # Só para decisão interna (retry); nunca vai para o cliente.
        self.upstream_status = upstream_status


class Forbidden(AppError):
    """A conta existe, mas não tem permissão para a operação."""

    status_code = 403
    code = "forbidden"
    message = "Esta conta não pode fazer essa operação."


class RefundNotAllowed(AppError):
    """O gateway não permite estornar esta cobrança (estado dela no gateway)."""

    status_code = 409
    code = "refund_not_allowed"
    message = (
        "O gateway não permite estornar esta cobrança: ela foi baixada manualmente, "
        "sem passar pelo processamento do gateway."
    )


class InvalidWebhookToken(AppError):
    status_code = 401
    code = "invalid_webhook_token"
    message = "Token do webhook inválido."


class WebhookNotConfigured(AppError):
    """Sem GATEWAY_WEBHOOK_TOKEN no ambiente o webhook recusa tudo (falha fechada)."""

    status_code = 503
    code = "webhook_not_configured"
    message = "Webhook não configurado."


class InvalidWebhookPayload(AppError):
    status_code = 400
    code = "invalid_webhook_payload"
    message = "Corpo do webhook inválido."


_HTTP_CODES = {401: "unauthorized", 403: "forbidden", 404: "not_found", 405: "method_not_allowed"}
_HTTP_MESSAGES = {404: "Recurso não encontrado.", 405: "Método não permitido."}


def error_response(
    status_code: int, code: str, message: str, headers: dict[str, str] | None = None, **extra
) -> JSONResponse:
    """Monta a resposta de erro no formato padrão."""
    body = {"error": {"code": code, "message": message, **extra}}
    return JSONResponse(status_code=status_code, content=body, headers=headers)


async def app_error_handler(request: Request, exc: AppError) -> JSONResponse:
    if exc.detail:
        logger.warning("%s: %s", exc.code, exc.detail)
    return error_response(exc.status_code, exc.code, exc.message, headers=exc.headers)


async def validation_error_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    """422 com a lista de campos inválidos, sem repetir o valor enviado."""
    fields = [
        {
            "field": ".".join(str(part) for part in err["loc"] if part != "body"),
            "message": err["msg"].removeprefix("Value error, "),
        }
        for err in exc.errors()
    ]
    return error_response(422, "validation_error", "Dados inválidos.", fields=fields)


async def http_error_handler(request: Request, exc: StarletteHTTPException) -> JSONResponse:
    """Padroniza erros do próprio framework (rota inexistente, método errado etc.)."""
    code = _HTTP_CODES.get(exc.status_code, "http_error")
    detail = exc.detail if isinstance(exc.detail, str) else "Erro na requisição."
    message = _HTTP_MESSAGES.get(exc.status_code, detail)
    return error_response(exc.status_code, code, message, headers=exc.headers)


async def unhandled_error_handler(request: Request, exc: Exception) -> JSONResponse:
    """Qualquer erro inesperado: registra no log e responde genérico (sem stack trace)."""
    logger.exception("Erro não tratado em %s %s", request.method, request.url.path)
    return error_response(500, AppError.code, AppError.message)


def register_error_handlers(app: FastAPI) -> None:
    """Liga todos os handlers na aplicação."""
    app.add_exception_handler(AppError, app_error_handler)
    app.add_exception_handler(RequestValidationError, validation_error_handler)
    app.add_exception_handler(StarletteHTTPException, http_error_handler)
    app.add_exception_handler(Exception, unhandled_error_handler)