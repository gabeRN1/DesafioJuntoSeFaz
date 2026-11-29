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
    gateway_webhook_token: SecretStr = SecretStr("")  # vazio = webhook desligado

    # IPs/redes dos proxies de confiança (ex.: "*" no Render/Railway). Vazio = não confia
    # em X-Forwarded-For. Sem isso, atrás de proxy todos os usuários dividem o mesmo IP
    # (e, portanto, o mesmo rate limit).
    trusted_proxies: str = ""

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

    @field_validator("gateway_webhook_token")
    @classmethod
    def validate_webhook_token(cls, value: SecretStr) -> SecretStr:
        """Vazio desliga o webhook; preenchido, precisa ter o tamanho que o Asaas exige."""
        raw = value.get_secret_value()
        if raw and len(raw) < 32:
            raise ValueError("GATEWAY_WEBHOOK_TOKEN precisa ter 32+ caracteres (regra do Asaas).")
        return value

    @property
    def trusted_proxies_list(self) -> list[str]:
        """Proxies de confiança como lista, ignorando itens vazios."""
        return [h.strip() for h in self.trusted_proxies.split(",") if h.strip()]

    @property
    def cors_origins_list(self) -> list[str]:
        """Origens do CORS como lista, ignorando itens vazios."""
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

@lru_cache
def get_settings() -> Settings:
    """Cria o Settings uma única vez e reaproveita nas próximas chamadas."""
    return Settings()