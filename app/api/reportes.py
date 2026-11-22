"""Consulta administrativa de reportes; no modifica datos."""

from datetime import datetime
from typing import Any

from fastapi import APIRouter, Query

from app.application import reportes
from app.application.comun import UseCaseError, instante_utc
from app.application.schemas import Id
from app.core.security import AdminActor, SessionDep
from app.infrastructure.models import Person, PhysicalUnit

router = APIRouter(prefix="/reports", tags=["reportes"])


@router.get("/summary")
def consultar_resumen(_actor: AdminActor, sesion: SessionDep) -> dict[str, Any]:
    return reportes.resumen(sesion)


@router.get("/tracking")
def consultar_seguimiento(
    _actor: AdminActor,
    sesion: SessionDep,
    person_id: Id | None = None,
    unit_id: Id | None = None,
    starts_at: datetime | None = None,
    ends_at: datetime | None = None,
    page: int = Query(1, ge=1, le=10000),
    limit: int = Query(20, ge=1, le=100),
) -> dict[str, Any]:
    if person_id is None and unit_id is None:
        raise UseCaseError(422, "Selecciona una persona o una unidad física")
    if person_id is not None and sesion.get(Person, person_id) is None:
        raise UseCaseError(404, "Persona no encontrada")
    if unit_id is not None and sesion.get(PhysicalUnit, unit_id) is None:
        raise UseCaseError(404, "Unidad no encontrada")
    desde = instante_utc(starts_at, "Desde") if starts_at is not None else None
    hasta = instante_utc(ends_at, "Hasta") if ends_at is not None else None
    if desde is not None and hasta is not None and desde >= hasta:
        raise UseCaseError(422, "El fin del filtro debe ser posterior al inicio")
    return reportes.seguimiento(sesion, person_id, unit_id, desde, hasta, limit, page)
