from functools import lru_cache

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

CLAVE_JWT_DESARROLLO = "dev-only-not-for-production-secret-32chars"


class Configuracion(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_env: str = "development"
    database_url: str = "postgresql+psycopg://epcc:epcc@localhost:5433/epcc_prestamos"
    database_wait_seconds: int = Field(default=30, ge=1, le=300)
    jwt_secret: SecretStr = Field(default=SecretStr(CLAVE_JWT_DESARROLLO))
    access_token_minutes: int = 30
    reservation_lead_minutes: int = Field(default=15, ge=1, le=180)


@lru_cache
def obtener_configuracion() -> Configuracion:
    configuracion = Configuracion()
    if configuracion.app_env == "production":
        clave = configuracion.jwt_secret.get_secret_value()
        if clave == CLAVE_JWT_DESARROLLO or len(clave) < 32:
            raise ValueError("Configura un JWT_SECRET propio de al menos 32 caracteres")
    return configuracion
