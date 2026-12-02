"""Autenticación, cuentas y perfiles."""

from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import or_, select

from app.application import usuarios
from app.application.esquemas import (
    CambioRol,
    EdicionPersona,
    Identificador,
    PersonaSalida,
    RegistroPersona,
    RespuestaToken,
)
from app.core.configuracion import obtener_configuracion
from app.core.seguridad import (
    ActorAdministrador,
    ActorAutenticado,
    CuentaActual,
    SesionPeticion,
    emitir_token,
    invalidar_sesiones,
    verificar_contrasena,
)
from app.infrastructure.modelos import (
    Cuenta,
    EstadoPersona,
    PerfilDocente,
    PerfilEstudiante,
    Persona,
    Rol,
)

router = APIRouter()


@router.post(
    "/auth/token",
    response_model=RespuestaToken,
    tags=["usuarios"],
    operation_id="login_auth_token_post",
)
def iniciar_sesion(
    formulario: Annotated[OAuth2PasswordRequestForm, Depends()], sesion: SesionPeticion
) -> RespuestaToken:
    cuenta = sesion.scalar(select(Cuenta).where(Cuenta.usuario == formulario.username))
    if (
        cuenta is None
        or not cuenta.activo
        or cuenta.persona.estado != EstadoPersona.ACTIVA
        or not verificar_contrasena(formulario.password, cuenta.hash_contrasena)
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Usuario o contraseña incorrectos",
            headers={"WWW-Authenticate": "Bearer"},
        )
    cuenta.ultimo_acceso = datetime.now(UTC)
    return RespuestaToken(
        token_acceso=emitir_token(cuenta),
        expira_en=obtener_configuracion().access_token_minutes * 60,
    )


@router.post(
    "/auth/logout", status_code=204, tags=["usuarios"], operation_id="logout_auth_logout_post"
)
def cerrar_sesion(cuenta: CuentaActual, sesion: SesionPeticion) -> None:
    invalidar_sesiones(sesion, cuenta)


@router.get("/me", response_model=PersonaSalida, tags=["usuarios"], operation_id="me_me_get")
def consultar_mi_perfil(actor: ActorAutenticado) -> Persona:
    return actor


@router.post(
    "/people",
    response_model=PersonaSalida,
    status_code=201,
    tags=["usuarios"],
    operation_id="register_person_people_post",
)
def registrar_persona(
    datos: RegistroPersona, actor: ActorAdministrador, sesion: SesionPeticion
) -> Persona:
    return usuarios.registrar_persona(sesion, datos, actor)


@router.get(
    "/people",
    response_model=list[PersonaSalida],
    tags=["usuarios"],
    operation_id="list_people_people_get",
)
def listar_personas(
    _actor: ActorAdministrador,
    sesion: SesionPeticion,
    state: EstadoPersona | None = None,
    role: Rol | None = None,
    search: str | None = Query(default=None, max_length=100),
    limit: int = Query(default=100, ge=1, le=500),
) -> list[Persona]:
    consulta = select(Persona)
    if role is not None:
        consulta = consulta.where(Persona.rol == role)
    if search:
        termino = f"%{search.strip()}%"
        consulta = consulta.where(
            or_(
                Persona.nombre_completo.ilike(termino),
                Persona.cui.ilike(termino),
                Persona.perfil_estudiante.has(PerfilEstudiante.codigo_universitario.ilike(termino)),
                Persona.perfil_docente.has(PerfilDocente.codigo_institucional.ilike(termino)),
            )
        )
    if state is not None:
        consulta = consulta.where(Persona.estado == state)
    return list(sesion.scalars(consulta.order_by(Persona.nombre_completo).limit(limit)).all())


@router.get(
    "/people/{person_id}",
    response_model=PersonaSalida,
    tags=["usuarios"],
    operation_id="get_person_people__person_id__get",
)
def consultar_persona(
    person_id: Identificador, _actor: ActorAdministrador, sesion: SesionPeticion
) -> Persona:
    persona = sesion.get(Persona, person_id)
    if persona is None:
        raise HTTPException(status_code=404, detail="Persona no encontrada")
    return persona


@router.patch(
    "/people/{person_id}",
    response_model=PersonaSalida,
    tags=["usuarios"],
    operation_id="edit_person_people__person_id__patch",
)
def modificar_persona(
    person_id: Identificador,
    datos: EdicionPersona,
    actor: ActorAdministrador,
    sesion: SesionPeticion,
) -> Persona:
    return usuarios.editar_persona(sesion, person_id, datos, actor)


@router.patch(
    "/people/{person_id}/role",
    response_model=PersonaSalida,
    tags=["usuarios"],
    operation_id="change_role_people__person_id__role_patch",
)
def registrar_cambio_rol(
    person_id: Identificador, datos: CambioRol, actor: ActorAdministrador, sesion: SesionPeticion
) -> Persona:
    return usuarios.cambiar_rol(sesion, person_id, datos, actor)


@router.post(
    "/people/{person_id}/deactivate",
    response_model=PersonaSalida,
    tags=["usuarios"],
    operation_id="deactivate_person_people__person_id__deactivate_post",
)
def registrar_baja_persona(
    person_id: Identificador, actor: ActorAdministrador, sesion: SesionPeticion
) -> Persona:
    return usuarios.desactivar_cuenta(sesion, person_id, actor)


@router.post("/people/{person_id}/activate", response_model=PersonaSalida, tags=["usuarios"])
def reactivar_persona(
    person_id: Identificador, actor: ActorAdministrador, sesion: SesionPeticion
) -> Persona:
    return usuarios.activar_cuenta(sesion, person_id, actor)


@router.delete("/people/{person_id}", status_code=204, tags=["usuarios"])
def borrar_persona(
    person_id: Identificador, actor: ActorAdministrador, sesion: SesionPeticion
) -> None:
    usuarios.eliminar_persona(sesion, person_id, actor)
