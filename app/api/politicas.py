"""Consulta y publicación de políticas."""

from datetime import datetime
from typing import Any, Literal

from fastapi import APIRouter
from sqlalchemy import select

from app.application import politicas
from app.application.comun import UseCaseError, ahora, instante_utc
from app.application.schemas import Id, PolicyCreate, PolicyOut
from app.core.security import AdminActor, MemberActor, SessionDep
from app.infrastructure.modelos_sql import VersionDeLaPolitica
from app.infrastructure.models import LoanPolicy, Person, Role

router = APIRouter()


@router.get("/policies", response_model=list[PolicyOut], tags=["políticas"])
def listar_politicas(
    _actor: MemberActor,
    sesion: SessionDep,
    role: Role | None = None,
    item_type_id: Id | None = None,
    current: bool = False,
    status: Literal["VIGENTE", "PROGRAMADA", "FINALIZADA"] | None = None,
) -> list[PolicyOut]:
    consulta = select(LoanPolicy)
    if role is not None:
        consulta = consulta.where(LoanPolicy.role == role)
    if item_type_id is not None:
        consulta = consulta.where(LoanPolicy.item_type_id == item_type_id)
    instante = ahora()
    if status == "PROGRAMADA":
        consulta = consulta.where(LoanPolicy.active.is_(True), LoanPolicy.valid_from > instante)
    elif status == "FINALIZADA":
        consulta = consulta.where(
            LoanPolicy.active.is_(False) | (LoanPolicy.valid_until <= instante)
        )
    elif current or status == "VIGENTE":
        consulta = consulta.where(
            LoanPolicy.active.is_(True),
            LoanPolicy.valid_from <= instante,
            LoanPolicy.valid_until.is_(None) | (LoanPolicy.valid_until > instante),
        )
    filas = sesion.scalars(
        consulta.order_by(LoanPolicy.item_type_id, LoanPolicy.role, LoanPolicy.version)
    )
    return [politicas.salida_politica(sesion, fila) for fila in filas]


@router.get("/policies/applicable", tags=["políticas"])
def politica_aplicable(
    item_type_id: Id,
    actor: MemberActor,
    sesion: SessionDep,
    person_id: Id | None = None,
    starts_at: datetime | None = None,
) -> dict[str, Any]:
    persona = actor
    if person_id is not None and person_id != actor.id:
        if not actor.is_admin:
            raise UseCaseError(403, "Solo puedes consultar tu política")
        objetivo = sesion.get(Person, person_id)
        if objetivo is None:
            raise UseCaseError(404, "Persona no encontrada")
        persona = objetivo
    politicas.validar_acceso(persona)
    instante = instante_utc(starts_at, "Fecha") if starts_at else ahora()
    return politicas.buscar_politica_vigente(sesion, persona.role, item_type_id, instante)


@router.post("/policies", response_model=PolicyOut, status_code=201, tags=["políticas"])
def publicar_politica(datos: PolicyCreate, actor: AdminActor, sesion: SessionDep) -> PolicyOut:
    return politicas.salida_politica(sesion, politicas.publicar_politica(sesion, datos, actor))


@router.get("/policies/{identificador}/history", tags=["políticas"])
def historial_politica(identificador: Id, _actor: AdminActor, sesion: SessionDep) -> list[str]:
    if sesion.get(LoanPolicy, identificador) is None:
        raise UseCaseError(404, "Política no encontrada")
    return list(
        sesion.scalars(
            select(VersionDeLaPolitica.contenido)
            .where(
                VersionDeLaPolitica.id_politica == identificador,
            )
            .order_by(VersionDeLaPolitica.id_version)
        )
    )
