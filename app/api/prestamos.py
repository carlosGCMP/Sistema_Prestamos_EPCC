"""Consulta, entrega y devolución de préstamos."""

from fastapi import APIRouter, Query

from app.application import consultas_prestamos, prestamos
from app.application.consultas_prestamos import FiltroPrestamo
from app.application.esquemas import (
    AltaPrestamo,
    BandejaPrestamos,
    Identificador,
    PrestamoSalida,
    RegistroDevolucion,
)
from app.core.seguridad import ActorAdministrador, ActorAutenticado, SesionPeticion

router = APIRouter()


@router.get("/loans", response_model=list[PrestamoSalida], tags=["préstamos"])
def listar_prestamos(
    actor: ActorAutenticado,
    sesion: SesionPeticion,
    limit: int = Query(default=100, ge=1, le=500),
    loan_id: Identificador | None = None,
) -> list[PrestamoSalida]:
    return consultas_prestamos.listar_prestamos(actor, sesion, limit, loan_id)


@router.get("/loans/overview", tags=["préstamos"])
def vista_prestamos(
    actor: ActorAutenticado,
    sesion: SesionPeticion,
    filter_by: FiltroPrestamo | None = None,
    page: int = Query(default=1, ge=1, le=100_000),
    limit: int = Query(default=25, ge=1, le=100),
) -> BandejaPrestamos:
    return consultas_prestamos.vista_prestamos(actor, sesion, filter_by, page, limit)


@router.post("/loans", response_model=PrestamoSalida, status_code=201, tags=["préstamos"])
def entregar_prestamo(
    datos: AltaPrestamo, actor: ActorAdministrador, sesion: SesionPeticion
) -> PrestamoSalida:
    return prestamos.salida_prestamo(sesion, prestamos.entregar(sesion, datos, actor))


@router.post("/loans/{identificador}/return", response_model=PrestamoSalida, tags=["préstamos"])
def devolver_prestamo(
    identificador: Identificador,
    datos: RegistroDevolucion,
    actor: ActorAdministrador,
    sesion: SesionPeticion,
) -> PrestamoSalida:
    return prestamos.salida_prestamo(
        sesion, prestamos.devolver(sesion, identificador, datos, actor)
    )
