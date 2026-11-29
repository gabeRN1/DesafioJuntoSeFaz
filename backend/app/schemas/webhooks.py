"""Schemas de entrada para webhooks do gateway Asaas.

São de propósito permissivos: o Asaas manda formatos diferentes por evento, e responder
erro a um evento válido faria ele reenviar e, depois de várias falhas, pausar a fila.
"""
from pydantic import BaseModel, ConfigDict, Field


class AsaasWebhookPayment(BaseModel):
    """Dados mínimos da cobrança dentro do evento de webhook do Asaas."""

    model_config = ConfigDict(extra="ignore")

    id: str = Field(min_length=1, max_length=100)
    status: str | None = Field(default=None, max_length=40)
    external_reference: str | None = Field(default=None, alias="externalReference", max_length=100)


class AsaasWebhookPayload(BaseModel):
    """Payload raiz enviado pelo Asaas no POST do webhook."""

    model_config = ConfigDict(extra="ignore")

    id: str = Field(min_length=1, max_length=100)
    event: str = Field(min_length=1, max_length=60)
    payment: AsaasWebhookPayment | None = None
