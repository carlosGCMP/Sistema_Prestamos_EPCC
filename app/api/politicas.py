"""Consulta y publicación de políticas."""

from datetime import datetime
from typing import Any, Literal

from fastapi import APIRouter
from sqlalchemy import select

from app.application import politicas
from app.application.comun import ErrorCasoUso, ahora, instante_utc
from app.application.esquemas import AltaPolitica, Identificador, PoliticaSalida
from app.core.seguridad import ActorAdministrador, ActorAutenticado, SesionPeticion
from app.infrastructure.modelos import Persona, PoliticaPrestamo, Rol
from app.infrastructure.modelos_sql import VersionDeLaPolitica

router = APIRouter()


@router.get("/policies", response_model=list[PoliticaSalida], tags=["políticas"])
def listar_politicas(
    _actor: ActorAutenticado,
    sesion: SesionPeticion,
    role: Rol | None = None,
    item_type_id: Identificador | None = None,
    current: bool = False,
    status: Literal["VIGENTE", "PROGRAMADA", "FINALIZADA"] | None = None,
) -> list[PoliticaSalida]:
    consulta = select(PoliticaPrestamo)
    if role is not None:
        consulta = consulta.where(PoliticaPrestamo.rol == role)
    if item_type_id is not None:
        consulta = consulta.where(PoliticaPrestamo.tipo_bien_id == item_type_id)
    instante = ahora()
    if status == "PROGRAMADA":
        consulta = consulta.where(
            PoliticaPrestamo.activo.is_(True), PoliticaPrestamo.vigente_desde > instante
        )
    elif status == "FINALIZADA":
        consulta = consulta.where(
            PoliticaPrestamo.activo.is_(False) | (PoliticaPrestamo.vigente_hasta <= instante)
        )
    elif current or status == "VIGENTE":
        consulta = consulta.where(
            PoliticaPrestamo.activo.is_(True),
            PoliticaPrestamo.vigente_desde <= instante,
            PoliticaPrestamo.vigente_hasta.is_(None) | (PoliticaPrestamo.vigente_hasta > instante),
        )
    filas = sesion.scalars(
        consulta.order_by(
            PoliticaPrestamo.tipo_bien_id, PoliticaPrestamo.rol, PoliticaPrestamo.version
        )
    )
    return [politicas.salida_politica(sesion, fila) for fila in filas]


@router.get("/policies/applicable", tags=["políticas"])
def politica_aplicable(
    item_type_id: Identificador,
    actor: ActorAutenticado,
    sesion: SesionPeticion,
    person_id: Identificador | None = None,
    starts_at: datetime | None = None,
) -> dict[str, Any]:
    persona = actor
    if person_id is not None and person_id != actor.id:
        if not actor.es_admin:
            raise ErrorCasoUso(403, "Solo puedes consultar tu política")
        objetivo = sesion.get(Persona, person_id)
        if objetivo is None:
            raise ErrorCasoUso(404, "Persona no encontrada")
        persona = objetivo
    politicas.validar_acceso(persona)
    instante = instante_utc(starts_at, "Fecha") if starts_at else ahora()
    return politicas.buscar_politica_vigente(sesion, persona.rol, item_type_id, instante)


@router.post("/policies", response_model=PoliticaSalida, status_code=201, tags=["políticas"])
def publicar_politica(
    datos: AltaPolitica, actor: ActorAdministrador, sesion: SesionPeticion
) -> PoliticaSalida:
    return politicas.salida_politica(sesion, politicas.publicar_politica(sesion, datos, actor))


@router.get("/policies/{identificador}/history", tags=["políticas"])
def historial_politica(
    identificador: Identificador, _actor: ActorAdministrador, sesion: SesionPeticion
) -> list[str]:
    if sesion.get(PoliticaPrestamo, identificador) is None:
        raise ErrorCasoUso(404, "Política no encontrada")
    return list(
        sesion.scalars(
            select(VersionDeLaPolitica.contenido)
            .where(
                VersionDeLaPolitica.id_politica == identificador,
            )
            .order_by(VersionDeLaPolitica.id_version)
        )
    )
