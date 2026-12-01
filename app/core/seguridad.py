from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Annotated, Any

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from pwdlib import PasswordHash
from sqlalchemy import select, update
from sqlalchemy.orm import Session, joinedload

from app.core.configuracion import obtener_configuracion
from app.infrastructure.base_datos import obtener_sesion
from app.infrastructure.modelos import Cuenta, EstadoPersona, Persona, Rol

generador_hash = PasswordHash.recommended()
esquema_oauth2 = OAuth2PasswordBearer(tokenUrl="/auth/token")
# FastAPI comparte la sesión entre autenticación y ruta y finaliza antes de responder.
SesionPeticion = Annotated[Session, Depends(obtener_sesion, scope="function")]


def calcular_hash_contrasena(contrasena: str) -> str:
    if len(contrasena) < 12:
        raise ValueError("La contraseña debe tener al menos 12 caracteres")
    return generador_hash.hash(contrasena)


def verificar_contrasena(contrasena: str, hash_guardado: str) -> bool:
    return generador_hash.verify(contrasena, hash_guardado)


def invalidar_sesiones(sesion: Session, cuenta: Cuenta) -> None:
    # Incremento atómico: un cierre de sesión simultáneo no puede pisar otro cambio.
    sesion.execute(
        update(Cuenta)
        .where(Cuenta.id == cuenta.id)
        .values(version_sesion=Cuenta.version_sesion + 1)
    )


def emitir_token(cuenta: Cuenta) -> str:
    configuracion = obtener_configuracion()
    instante = datetime.now(UTC)
    contenido = {
        "sub": str(cuenta.id),
        "person_id": str(cuenta.persona_id),
        "session_version": cuenta.version_sesion,
        "iat": instante,
        "exp": instante + timedelta(minutes=configuracion.access_token_minutes),
    }
    return jwt.encode(contenido, configuracion.jwt_secret.get_secret_value(), algorithm="HS256")


def obtener_cuenta_actual(
    token: Annotated[str, Depends(esquema_oauth2)],
    sesion: SesionPeticion,
) -> Cuenta:
    sin_autorizacion = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Credenciales inválidas o sesión vencida",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        contenido: dict[str, Any] = jwt.decode(
            token, obtener_configuracion().jwt_secret.get_secret_value(), algorithms=["HS256"]
        )
        cuenta_id = int(contenido["sub"])
        version_sesion = int(contenido["session_version"])
        if not 0 < cuenta_id <= 9223372036854775807:
            raise ValueError("Identificador fuera de rango")
    except (jwt.PyJWTError, KeyError, TypeError, ValueError) as error:
        raise sin_autorizacion from error

    cuenta = sesion.scalar(
        select(Cuenta).options(joinedload(Cuenta.persona)).where(Cuenta.id == cuenta_id)
    )
    if (
        cuenta is None
        or not cuenta.activo
        or cuenta.version_sesion != version_sesion
        or cuenta.persona.estado != EstadoPersona.ACTIVA
    ):
        raise sin_autorizacion
    return cuenta


def exigir_roles(*roles: Rol) -> Callable[..., Persona]:
    def verificar_rol(
        cuenta: Annotated[Cuenta, Depends(obtener_cuenta_actual)],
    ) -> Persona:
        if cuenta.persona.rol not in roles:
            raise HTTPException(status_code=403, detail="No tiene permiso para esta operación")
        return cuenta.persona

    return verificar_rol


CuentaActual = Annotated[Cuenta, Depends(obtener_cuenta_actual)]


def exigir_admin(cuenta: CuentaActual) -> Persona:
    if not cuenta.persona.es_admin:
        raise HTTPException(status_code=403, detail="Se requiere atribución administrativa")
    return cuenta.persona


ActorAdministrador = Annotated[Persona, Depends(exigir_admin)]
ActorAutenticado = Annotated[
    Persona,
    Depends(exigir_roles(Rol.ESTUDIANTE, Rol.DOCENTE, Rol.ADMINISTRATIVO, Rol.ADMIN_INVENTARIO)),
]
