"""Configurações da aplicação, lidas de variáveis de ambiente (.env)."""
from functools import lru_cache
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from pydantic import SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# O painel do Neon (e o PgBouncer) entregam a URL com parâmetros que o driver psycopg
# não entende. Eles são removidos; o "sslmode" é preservado porque o Neon exige TLS.
DB_PARAMS_IGNORED = {"pgbouncer", "connection_limit", "pool_timeout", "max_connections"}


def normalize_database_url(url: str) -> str:
    """Deixa a URL do banco no formato que o SQLAlchemy com psycopg entende.

    - `postgres://` e `postgresql://` (como o Neon entrega) viram `postgresql+psycopg://`
    - parâmetros que o driver não entende (ex.: `pgbouncer=true`) saem
    - `sslmode` continua lá: o Neon e o Render exigem conexão criptografada
    """
    parts = urlsplit(url.strip())
    if not parts.scheme:
        return url.strip()

    scheme = parts.scheme
    if scheme not in ("postgres", "postgresql", "postgresql+psycopg", "postgresql+psycopg2"):
        # SQLite (usado nos testes) e qualquer outro esquema entram como vieram.
        return url.strip()

    if scheme in ("postgres", "postgresql"):
        scheme = "postgresql+psycopg"
    else:
        scheme = "postgresql+psycopg"

    query = [(key, value) for key, value in parse_qsl(parts.query) if key not in DB_PARAMS_IGNORED]
    return urlunsplit((scheme, parts.netloc, parts.path, urlencode(query), parts.fragment))


class Settings(BaseSettings):
    """Todas as configurações vêm do ambiente; nada sensível fica harcoded dentro do código"""

    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore", hide_input_in_errors=True,
    )

    database_url: str

    # Pool de conexões. Em banco serverless (Neon) o pool é pequeno de propósito: o
    # pooler do Neon (host "-pooler") e o limite de conexões do plano pedem moderação.
    db_pool_size: int = 5
    db_max_overflow: int = 5
    db_pool_timeout: int = 30
    db_pool_recycle: int = 1800
    db_pool_pre_ping: bool = True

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

    @field_validator("database_url")
    @classmethod
    def validate_database_url(cls, value: str) -> str:
        """Aceita a URL como o Neon/Render entregam e deixa no formato do driver."""
        return normalize_database_url(value)

    @property
    def trusted_proxies_list(self) -> list[str]:
        """Proxies de confiança como lista, ignorando itens vazios."""
        return [h.strip() for h in self.trusted_proxies.split(",") if h.strip()]

    @property
    def cors_origins_list(self) -> list[str]:
        """Origens do CORS como lista, ignorando itens vazios."""
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def is_sqlite(self) -> bool:
        """Os testes rodam em SQLite, que não aceita os parâmetros de pool do Postgres."""
        return self.database_url.startswith("sqlite")

    @property
    def database_engine_kwargs(self) -> dict[str, object]:
        """Ajustes do engine conforme o banco: pool no Postgres, nada no SQLite."""
        if self.is_sqlite:
            return {"connect_args": {"check_same_thread": False}}
        return {
            "pool_pre_ping": self.db_pool_pre_ping,
            "pool_size": self.db_pool_size,
            "max_overflow": self.db_max_overflow,
            "pool_timeout": self.db_pool_timeout,
            "pool_recycle": self.db_pool_recycle,
        }


@lru_cache
def get_settings() -> Settings:
    """Cria o Settings uma única vez e reaproveita nas próximas chamadas."""
    return Settings()
