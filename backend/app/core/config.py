"""Configurações da aplicação, lidas de variáveis de ambiente (.env)."""
from functools import lru_cache

from pydantic import SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    """Todas as configurações vêm do ambiente; nada sensível fica harcoded dentro do código"""

    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore", hide_input_in_errors=True,
    )

    database_url: str

    secret_key: SecretStr
    access_token_expire_minutes: int = 30

    cors_origins: str = "http://localhost:5173"
 
    # Rate Limit (formato do SlowApi)
 
    rate_limit_payments: str = "10/minute"
    rate_limit_auth: str = "5/minute"

    gateway_base_url: str = "https://api-sandbox.asaas.com/v3"
    gateway_api_key: SecretStr
    gateway_webhook_token: SecretStr = SecretStr("")

    @field_validator("secret_key")
    @classmethod

    def validate_secret_key(cls, value: SecretStr) -> SecretStr:
            """Falha ao subir se a chave for curta ou for o valor de exemplo"""
            raw = value.get_secret_value()
            if len(raw) < 32 or raw.startswith("troque-"):
                raise ValueError(
                    "SECRET_KEY inválida: use 32+ caracteres aleatórios. Gere com: "
                    'python -c "import secrets; print(secrets.token_urlsafe(48))"'
                )
            return value

    @property
    def cors_origins_list(self) -> list[str]:
        """Origens do CORS como lista, ignorando itens vazios."""
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

@lru_cache
def get_settings() -> Settings:
    """Cria o Settings uma única vez e reaproveita nas próximas chamadas."""
    return Settings()